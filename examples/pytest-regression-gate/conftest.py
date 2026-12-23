"""pytest wiring: two options, a place to collect scores, and a report at the end."""

import pytest

REPORT = pytest.StashKey[str]()


def pytest_addoption(parser):
    parser.addoption("--app-version", default="v1", help="which version of the app to test")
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
    def show(text):
        request.config.stash[REPORT] = text

    return show


def pytest_collection_modifyitems(items):
    items.sort(key=lambda item: item.name == "test_no_real_regression")  # the gate runs last


def pytest_terminal_summary(terminalreporter, config):
    if REPORT in config.stash:
        terminalreporter.section("osel regression gate")
        terminalreporter.write_line(config.stash[REPORT])
