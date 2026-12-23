"""pytest wiring: two options, a place to collect scores, and a report at the end."""

import pytest
import support_bot

REPORT = pytest.StashKey[str]()


def pytest_addoption(parser):
    parser.addoption(
        "--app-version", default=support_bot.CURRENT_VERSION,
        help="which version of the app to test (default: %(default)s, the one under development)",
    )
    parser.addoption("--record-baseline", action="store_true", help="save the scores as the new baseline")


@pytest.fixture(scope="session")
def app_version(request):
    return request.config.getoption("--app-version")


@pytest.fixture(scope="session")
def scores():
    """{case id: score}, filled by the tests and read by the gate."""
    return {}


@pytest.fixture
def show_report(request):
    request.config.stash[REPORT] = "The gate stopped before it could compare anything. See the error above."

    def show(text):
        request.config.stash[REPORT] = text

    return show


def pytest_collection_modifyitems(items):
    items.sort(key=lambda item: item.name == "test_no_real_regression")  # the gate runs last


def pytest_terminal_summary(terminalreporter, config):
    if config.option.collectonly:
        return
    not_run = (
        "The regression gate did not run: no scores were compared with the baseline.\n"
        "Run the whole suite, in one process and without -k or --lf, to check for a regression."
    )
    terminalreporter.section("osel regression gate")
    terminalreporter.write_line(config.stash.get(REPORT, not_run))
