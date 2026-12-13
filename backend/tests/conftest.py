import os
import zipfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TAKEOUT_INNER_PATH = "Takeout/YouTube and YouTube Music/history/watch-history.json"


@pytest.fixture
def fixture_json_path() -> Path:
    return REPO_ROOT / "test_data" / "watch-history.json"


@pytest.fixture
def takeout_zip(tmp_path, fixture_json_path) -> Path:
    path = tmp_path / "Takeout.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(fixture_json_path, TAKEOUT_INNER_PATH)
    return path


def pytest_collection_modifyitems(config, items):
    if os.environ.get("AE_RUN_LIVE") == "1":
        return
    skip_live = pytest.mark.skip(reason="live test: set AE_RUN_LIVE=1")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip_live)
