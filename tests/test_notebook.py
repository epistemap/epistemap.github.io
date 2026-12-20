"""notebooks/update_lists.ipynb runs end to end on made-up downloads, with no network."""

import json
import sys
from pathlib import Path

import pytest

from epistemap import lists
from epistemap.openalex import OpenAlex
from tests import synthetic as syn

NOTEBOOK = Path(__file__).parent.parent / "notebooks" / "update_lists.ipynb"


def run_notebook() -> dict:
    namespace: dict = {}
    for cell in json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]:
        if cell["cell_type"] == "code":
            exec("".join(cell["source"]), namespace)
    return namespace


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository with a key in .streamlit/secrets.toml, opened in notebooks/."""
    (tmp_path / "notebooks").mkdir()
    (tmp_path / ".streamlit").mkdir()
    (tmp_path / ".streamlit" / "secrets.toml").write_text('OPENALEX_API_KEY = "test-key"\n')
    monkeypatch.chdir(tmp_path / "notebooks")
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(OpenAlex, "all_topics", lambda self, progress=None: syn.topic_rows())
    monkeypatch.setattr(
        OpenAlex, "all_institutions", lambda self, progress=None: syn.institution_rows()
    )
    return tmp_path


def test_notebook_is_committed_without_outputs():
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    assert all(not c.get("outputs") and not c.get("execution_count") for c in cells)


def test_notebook_downloads_checks_and_saves(repo, capsys):
    run_notebook()
    data = repo / "data"
    assert lists.load_list("topics", data) == syn.topic_rows()
    assert lists.load_list("institutions", data) == syn.institution_rows()
    info = lists.load_info(data)
    assert (info["topics"], info["institutions"]) == (12, 4)
    printed = capsys.readouterr().out
    assert "Checks passed." in printed and "test-key" not in printed


def test_notebook_refuses_a_broken_download(repo, monkeypatch):
    run_notebook()
    before = (repo / "data" / "institutions.csv").read_text()
    half = syn.institution_rows()[:2]
    monkeypatch.setattr(OpenAlex, "all_institutions", lambda self, progress=None: half)
    with pytest.raises(RuntimeError, match="incomplete download"):
        run_notebook()
    assert (repo / "data" / "institutions.csv").read_text() == before
