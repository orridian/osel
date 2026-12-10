# Integration evaluations (Task 1.6)

Rule applied: build only what existing architecture supports and what a user problem justifies. **No new integration code was added**: two of the five already exist, and the other three lack user evidence.

| Integration | User problem | Existing ecosystem | Proposed OSEL contribution | Design | Maintenance cost | Evidence needed | Prototype scope / status |
|---|---|---|---|---|---|---|---|
| **GitHub Actions** | "Fail my PR if the eval got worse" | Generic CI; lm-eval and others have no paired gate | Paired-CI regression gate | Composite action wrapping `osel check` | Low (exists) | None, it already exists | **Exists**: `integrations/github-action/`, tested by the `action-integration.yml` workflow. Demo: `examples/reference/ci-regression/` |
| **JSON interchange** | Feed results to dashboards and other tools | Many tools read JSON | Stable, documented run schema | `osel report --format json`, `osel check --json`, `docs/run-record.md` | Low | Requests for specific consumers | **Exists.** Next step: publish a JSON Schema file for the run record (small; good-first-issue draft) |
| **Pytest** | "Assert my model didn't regress in my test suite" | pytest; plain asserts on means | `assert` helper with paired CI | ~30-line helper: `osel.testing.assert_no_regression(baseline, current, require_ci=True)` over `compare_runs` + `find_regressions` | Low–medium (pytest version churn avoided by not writing a plugin) | 2+ testers asking to call it from tests | Not built. Users can call the SDK today (`docs/api.md` example) |
| **Hugging Face datasets** | "My eval set is on the Hub" | `datasets` library | Converter to OSEL JSONL | Doc recipe: `ds.to_json(...)` + field mapping; **no dependency on `datasets`** (PyYAML-only rule) | Low as docs, high as code | Testers using Hub datasets | Not built. A doc recipe is a good first issue |
| **MLflow** | "Log OSEL stats to my tracking server" | MLflow `evaluate`, tracking | Log aggregates + CI as metrics/params; attach the run JSON as an artifact | Doc recipe using `mlflow.log_metric`; no import in osel | Medium (MLflow API changes) | A real MLflow user asking | Not built. Revisit with evidence |

Recommendation: next build the **run-record JSON Schema** (helps all consumers). Build the **pytest helper** only after tester feedback asks for it.
