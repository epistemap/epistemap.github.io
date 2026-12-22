import json
from collections import Counter

import networkx as nx
import pytest

from epistemap import network as nw
from tests import synthetic as syn

SEED = {"T11147"}


@pytest.fixture(scope="module")
def members():
    return nw.select_members(syn.authors(), SEED, min_works=2)


def test_works_on_theme_comes_from_the_record():
    a = syn.authors()[0]
    assert nw.works_on(a, SEED) == a["topics"][0]["count"]
    assert nw.works_on(a, {"T00000"}) == 0


def test_people_with_one_work_are_dropped(members):
    assert len(members) == 30
    assert all(m["works_on_theme"] >= 2 for m in members)
    assert not any(m["display_name"].startswith("One-off") for m in members)


def test_most_works_first_and_capped():
    top = nw.select_members(syn.authors(), SEED, min_works=2, max_nodes=5)
    counts = [m["works_on_theme"] for m in top]
    assert len(top) == 5 and counts == sorted(counts, reverse=True)


def test_planted_groups_become_communities(members):
    G = nw.build_graph(members, SEED)
    for group in syn.GROUPS:
        found = Counter(
            d["community"] for _, d in G.nodes(data=True) if d["label"].startswith(group.title())
        )
        assert found.most_common(1)[0][1] >= 0.8 * sum(found.values())
    assert len({d["community"] for _, d in G.nodes(data=True)}) >= 3


def test_the_chosen_topic_never_explains_a_link(members):
    G = nw.build_graph(members, SEED)
    assert G.number_of_edges() > 0
    assert all("Misinformation" not in d["shared"] for *_, d in G.edges(data=True))


def test_every_node_can_be_drawn_and_sent_to_the_browser(members):
    G = nw.build_graph(members, SEED, hide_isolates=False)
    allowed = set(nw.COMMUNITY_COLORS) | {nw.OTHER_COLOR, nw.ISOLATE_COLOR}
    for _, d in G.nodes(data=True):
        assert {"x", "y", "size", "color", "label"} <= d.keys()
        assert d["color"] in allowed and "type" not in d
    json.dumps(nx.node_link_data(G, edges="edges"))  # attributes must be JSON-safe


def test_same_input_same_picture(members):
    a, b = nw.build_graph(members, SEED), nw.build_graph(members, SEED)
    assert nx.get_node_attributes(a, "x") == nx.get_node_attributes(b, "x")


def test_edge_table_lists_every_link_strongest_first(members):
    G = nw.build_graph(members, SEED)
    links = nw.edge_table(G)
    assert list(links.columns) == [
        "researcher_a",
        "openalex_a",
        "researcher_b",
        "openalex_b",
        "similarity",
        "shared",
    ]
    assert len(links) == G.number_of_edges()
    assert links["similarity"].is_monotonic_decreasing
    assert links["similarity"].between(0.15, 1).all()
    profiles = set(nw.node_table(G)["openalex"])
    assert set(links["openalex_a"]) | set(links["openalex_b"]) <= profiles
    assert (links["openalex_a"] != links["openalex_b"]).all()
    assert links["shared"].str.len().gt(0).all() and not links["shared"].str.contains(";").any()


def test_edge_table_of_an_empty_map_keeps_its_columns():
    links = nw.edge_table(nx.Graph())
    assert links.empty and "similarity" in links.columns
