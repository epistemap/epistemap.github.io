"""Checks on recorded real scopes; skipped until scripts/record_scope.py has been run."""

import gzip
import json
from pathlib import Path

import pytest

from epistemap import network as nw

FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.json.gz"))


@pytest.mark.parametrize("path", FIXTURES, ids=[p.name for p in FIXTURES])
def test_recorded_scope_maps(path):
    scope = json.loads(gzip.decompress(path.read_bytes()))
    topics = set(scope["topics"])
    members = nw.select_members(scope["authors"], topics, min_works=2)
    assert members and all(nw.works_on(m, topics) >= 2 for m in members)
    G = nw.build_graph(members, topics)
    assert G.number_of_nodes() > 0 and G.number_of_edges() > 0


def test_fixtures_folder_note():
    if not FIXTURES:
        pytest.skip("no recorded scope yet: run scripts/record_scope.py with a key")
