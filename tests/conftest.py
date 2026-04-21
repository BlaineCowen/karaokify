import pytest


def pytest_addoption(parser):
    parser.addoption("--run-integration", action="store_true", default=False,
                     help="Run integration tests (requires network, ffmpeg, yt-dlp, demucs)")
    parser.addoption("--run-gui", action="store_true", default=False,
                     help="Run GUI tests (requires a PySide6 display)")


def pytest_collection_modifyitems(config, items):
    skip_integration = pytest.mark.skip(reason="pass --run-integration to run")
    skip_gui = pytest.mark.skip(reason="pass --run-gui to run")
    for item in items:
        if "integration" in item.keywords and not config.getoption("--run-integration"):
            item.add_marker(skip_integration)
        if "gui" in item.keywords and not config.getoption("--run-gui"):
            item.add_marker(skip_gui)
