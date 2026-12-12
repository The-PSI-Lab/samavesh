"""Shared fixtures, isolated project database and machine-readable pytest evidence."""

import json
import os
from pathlib import Path

import pytest

from app import app
from scripts.validation_workbooks import DATA, load_datasets


OUTPUT = Path(os.environ.get("SAMAVESH_VALIDATION_OUTPUT", "validation_reports")).resolve()
try:
    EQUIPMENT, PLANTS, INVENTORY = load_datasets(Path(os.environ.get("SAMAVESH_VALIDATION_DATA", DATA)))
except FileNotFoundError:
    if os.environ.get("SAMAVESH_REQUIRE_VALIDATION_DATA") == "1":
        raise
    EQUIPMENT, PLANTS, INVENTORY = [], [], []


@pytest.fixture(scope="session")
def records():
    output = dict(inventory=INVENTORY, cases=[], influence=[], checks=[])
    yield output
    OUTPUT.mkdir(exist_ok=True, parents=True)
    (OUTPUT / "results.json").write_text(json.dumps(output, indent=2, ensure_ascii=False, default=str),
                                         encoding="utf-8")


@pytest.fixture(scope="module")
def local_app(tmp_path_factory):
    saved = app.config.copy()
    app.config.update(LOCAL_PROJECTS=True, PROJECT_DB=tmp_path_factory.mktemp("dataset-qa") / "projects.sqlite3",
                      TESTING=True)
    yield app
    app.config.update(saved)


@pytest.fixture(scope="module")
def chromium(local_app):
    from scripts.validation_browser import browser_session
    try:
        with browser_session(local_app) as opened:
            yield opened
    except OSError as error:
        pytest.skip(f"Local browser or loopback unavailable: {error}")
