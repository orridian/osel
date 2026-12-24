"""The GitHub Action's results table and comment. The GitHub API is faked on this computer."""

import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integrations/github-action"))
import summary  # noqa: E402

METRIC = {
    "metric": "exact_match",
    "baseline_mean": 0.8,
    "current_mean": 0.6,
    "delta": -0.2,
    "paired_ci_low": -0.5,
    "paired_ci_high": 0.0,
    "paired_n": 10,
}


class Table(unittest.TestCase):
    def test_shows_numbers_interval_and_exact_p(self):
        t = summary.table(
            {"comparison": {"metrics": [METRIC]}},
            {"metrics": [{"metric": "exact_match", "mcnemar_p": 0.5}]},
            1,
            "a.yaml",
        )
        self.assertIn("| <code>exact&#95;match</code> | 0.8000 | 0.6000 | -0.2000 | -0.5000 to +0.0000 | 0.500 | 10 |", t)  # noqa: E501
        self.assertIn("❌ Regression by the configured rule", t)

    def test_names_cannot_add_markup_or_mentions(self):
        t = summary.table(
            {"comparison": {"metrics": [{**METRIC, "metric": "x|y\n<img src=a> @me #1 www.b.c [a](http://b)"}]}},
            {},
            0,
            "a",
        )
        row = next(line for line in t.splitlines() if line.startswith("| <code>x"))
        self.assertEqual(row.count("|"), 8)
        for bad in ("<img", "@me", "&#64;m", " #1", "www.", "](", "http:"):
            self.assertNotIn(bad, row)

    def test_missing_output_still_gives_a_message(self):
        self.assertIn("could not be compared", summary.table({}, {}, 2, "a"))

    def test_no_baseline_is_not_reported_as_a_pass(self):
        t = summary.table({}, {}, 0, "a")
        self.assertIn("Nothing was compared", t)
        self.assertNotIn("✅", t)

    def test_two_configs_have_two_comments(self):
        self.assertNotEqual(summary.marker("a"), summary.marker("b"))


class Comment(unittest.TestCase):
    def setUp(self):
        test = self
        self.comments, self.calls, self.deny = [], [], False

        class Fake(BaseHTTPRequestHandler):
            def do(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                test.calls.append((self.command, self.path.split("?")[0]))
                self.send_response(403 if test.deny else 200)
                self.end_headers()
                if not test.deny:
                    self.wfile.write(json.dumps(test.comments if self.command == "GET" else {}).encode())
                del body

            do_GET = do_POST = do_PATCH = do

            def log_message(self, *a):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name) / "event.json"
        self.tmp.write_text(json.dumps({"pull_request": {"number": 7}}))
        env = {
            "GITHUB_API_URL": f"http://127.0.0.1:{self.server.server_port}",
            "GITHUB_TOKEN": "t",
            "GITHUB_REPOSITORY": "o/r",
            "GITHUB_EVENT_PATH": str(self.tmp),
        }
        self.env = mock.patch.dict("os.environ", env)
        self.env.start()
        self.body = summary.table({}, {}, 0, "a")

    def tearDown(self):
        self.env.stop()
        self.server.shutdown()
        self.server.server_close()

    def test_posts_once_then_updates(self):
        self.assertIn("posted", summary.comment(self.body))
        self.comments = [{"id": 5, "body": self.body, "user": {"type": "Bot"}}]
        self.assertIn("updated", summary.comment(self.body))
        self.assertEqual([c[0] for c in self.calls], ["GET", "POST", "GET", "PATCH"])

    def test_never_edits_a_persons_comment(self):
        self.comments = [{"id": 5, "body": self.body, "user": {"type": "User"}}]
        self.assertIn("posted", summary.comment(self.body))

    def test_no_permission_does_not_fail_the_job(self):
        self.deny = True
        f = self.tmp.with_name("body.md")
        f.write_text(self.body, encoding="utf-8")
        self.assertEqual(summary.main(["comment", str(f)]), 0)


if __name__ == "__main__":
    unittest.main()
