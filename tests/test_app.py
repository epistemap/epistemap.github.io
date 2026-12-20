"""Smoke tests: the whole app runs on made-up OpenAlex data, with no network."""

import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from epistemap import lists
from epistemap.openalex import OpenAlex
from tests import synthetic as syn

APP = str(Path(__file__).parent.parent / "streamlit_app.py")
AUTHORS = syn.authors()


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    st.cache_data.clear()
    st.cache_resource.clear()
    monkeypatch.setattr(lists, "load_list", syn.lists)
    monkeypatch.setattr(OpenAlex, "entity", lambda self, i: {"display_name": f"Small place {i}"})
    monkeypatch.setattr(OpenAlex, "authors_at", lambda self, t, i: (len(AUTHORS), AUTHORS))
    monkeypatch.setattr(OpenAlex, "authors_worldwide", lambda self, t, n=200: AUTHORS)


def app(**link) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.query_params.update(link)
    return at.run()


def pick(at: AppTest, box: str, value: str) -> AppTest:
    """What the search box reports after someone picks a suggestion."""
    at.session_state[box] = {"result": value, "search": "", "options_js": [], "key_react": "x"}
    return at.run()


def boxes(at: AppTest) -> list:
    return at.get("component_instance")


def researcher_table(at: AppTest) -> dict:
    table = at.tabs[1].get("bidi_component")[0]
    assert table.proto.component_name == "epistemap_researchers"
    return json.loads(table.proto.json)


def test_one_page_two_search_boxes_no_sidebar():
    at = app()
    assert not at.exception
    assert at.title[0].value == "epistemap"
    assert len(boxes(at)) == 2  # topics and institution, nothing else to fill in
    assert not at.multiselect and not at.selectbox and not at.text_input
    assert not at.sidebar.children
    assert at.button(key="build-map").disabled


def test_shared_link_draws_an_institution_map():
    at = app(topics="T11147", inst="I1")
    assert not at.exception
    assert at.title[0].value == "epistemap"  # the title never changes
    assert at.pills(key="i-I1").options == [
        "University of Example (UoE) · Exampletown, NL  :material/close:"
    ]
    assert [tab.label for tab in at.tabs] == ["Map", "Data"]
    assert "Each dot is a researcher" in at.tabs[0].markdown[0].value
    guide = at.tabs[0].expander[0]
    assert guide.label == "How to read the map"
    assert "0 (no weighted overlap) to 1 (the same weighted topic mix)" in guide.markdown[0].value
    assert "Select a name" in at.tabs[1].markdown[0].value
    chart = at.tabs[0].get("bidi_component")[0]
    assert chart.proto.component_name == "epistemap_network"
    payload = json.loads(chart.proto.json)
    result_elements = [
        element.type
        for element in at.main
        if element.type in {"bidi_component", "download_button", "popover"}
    ]
    assert result_elements == ["bidi_component", "bidi_component", "download_button", "popover"]
    table = researcher_table(at)
    assert len(table["rows"]) == 30  # the one-off authors are left out
    assert table["columns"] == [
        "Researcher",
        "Affiliation",
        "Works on topics",
        "Community",
    ]
    assert {row["profile"]: row["cells"][0] for row in table["rows"]} == {
        syn.url(node["id"]): node["name"] for node in payload["nodes"]
    }
    assert {(item["color"], item["label"]) for item in payload["legend"]} == {
        (node["color"], node["community"]) for node in payload["nodes"]
    }
    assert payload["edges"]
    labels = payload["edge_labels"]
    assert all("Misinformation" not in label for label in labels)
    assert all(0.15 <= score <= 1 and labels[index] for _, _, score, index in payload["edges"])
    assert at.get("download_button")[0].proto.label == "Download CSV"
    assert at.get("popover")[0].proto.popover.label == "Share results"
    assert at.get("code")[0].proto.code_text == "https://epistemap.github.io/?topics=T11147&inst=I1"


def test_build_map_submits_both_filters_together(monkeypatch):
    calls = []

    def fetch(self, topics, institution=None):
        calls.append((topics, institution))
        return (len(AUTHORS), AUTHORS) if institution else AUTHORS

    monkeypatch.setattr(OpenAlex, "authors_at", fetch)
    monkeypatch.setattr(OpenAlex, "authors_worldwide", fetch)
    at = pick(app(), "topic_box", "T11147")
    assert not at.exception
    assert at.session_state["topics"] == ["T11147"]
    assert at.session_state["topic_box"]["result"] is None  # ready for the next topic
    at = pick(at, "inst_box", "I887064364")
    at = pick(at, "inst_box", "I1")
    assert at.session_state["inst"] == ["I887064364", "I1"]
    assert at.pills(key="i-I887064364-I1")
    assert not at.tabs and not at.query_params and not calls

    at.button(key="build-map").click().run()
    assert not at.exception
    assert calls == [(["T11147"], ("I1", "I887064364"))]
    assert len(researcher_table(at)["rows"]) == 30
    assert at.query_params == {"topics": "T11147", "inst": "I887064364,I1"}
    assert at.get("code")[0].proto.code_text == (
        "https://epistemap.github.io/?topics=T11147&inst=I887064364,I1"
    )


def test_researcher_table_shows_all_openalex_affiliations(monkeypatch):
    profile = {
        **AUTHORS[0],
        "last_known_institutions": [
            {"id": "https://openalex.org/I999", "display_name": "Other University"},
            {"id": "https://openalex.org/I1", "display_name": "University of Example"},
        ],
    }
    authors = [profile, *AUTHORS[1:]]
    monkeypatch.setattr(OpenAlex, "authors_at", lambda self, t, i: (len(authors), authors))
    at = app(topics="T11147", inst="I1")

    row = next(row for row in researcher_table(at)["rows"] if row["profile"] == profile["id"])
    assert row["cells"][1] == "Other University · University of Example"


def test_removing_chips_keeps_the_last_results_until_the_next_build(monkeypatch):
    def unexpected_query(self, topics, institution):
        pytest.fail("OpenAlex should not be queried while editing filters")

    at = app(topics="T11147,T10557", inst="I1,I2")
    previous_table = researcher_table(at)
    previous_link = at.get("code")[0].proto.code_text
    st.cache_data.clear()
    monkeypatch.setattr(OpenAlex, "authors_at", unexpected_query)
    at.pills(key="t-T11147-T10557").set_value("T10557").run()
    assert not at.exception and at.session_state["topics"] == ["T11147"]
    at.pills(key="i-I1-I2").set_value("I1").run()
    assert at.session_state["inst"] == ["I2"]
    at.pills(key="i-I2").set_value("I2").run()
    assert not at.session_state["inst"]
    assert at.query_params == {"topics": "T11147,T10557", "inst": "I1,I2"}
    assert researcher_table(at) == previous_table
    assert at.get("code")[0].proto.code_text == previous_link

    at.button(key="build-map").click().run()
    assert not at.exception
    assert at.query_params == {"topics": "T11147"}
    assert len(researcher_table(at)["rows"]) == 30
    assert at.get("code")[0].proto.code_text == "https://epistemap.github.io/?topics=T11147"


def test_shared_link_to_an_institution_newer_than_the_list_still_works():
    at = app(topics="T11147", inst="I555")
    assert not at.exception
    assert at.pills(key="i-I555").options == ["Small place I555  :material/close:"]
    at = pick(at, "topic_box", "T10557")  # a rerun keeps it
    assert not at.exception and at.session_state["inst"] == ["I555"]


def test_topic_and_institution_sets_share_the_cache_across_links(monkeypatch):
    calls = []

    def fetch(self, topics, institution):
        calls.append((topics, institution))
        return len(AUTHORS), AUTHORS

    monkeypatch.setattr(OpenAlex, "authors_at", fetch)
    first = app(topics="T11147,T10557,T11147", inst="I1,I2,I1")
    second = app(topics="T10557,T11147", inst="I2,I1")

    assert not first.exception and not second.exception
    assert first.session_state["topics"] == ["T11147", "T10557"]
    assert second.session_state["topics"] == ["T10557", "T11147"]
    assert first.session_state["inst"] == ["I1", "I2"]
    assert second.session_state["inst"] == ["I2", "I1"]
    assert calls == [(["T10557", "T11147"], ("I1", "I2"))]


def test_a_map_without_links_reports_eligible_researchers(monkeypatch):
    monkeypatch.setattr(OpenAlex, "authors_at", lambda self, t, i: (1, AUTHORS[:1]))
    at = app(topics="T11147", inst="I1")

    assert not at.exception
    assert not at.tabs
    assert "no pair shared enough in their other topics" in at.info[0].value


def test_missing_lists_say_what_to_do(monkeypatch):
    monkeypatch.setattr(lists, "load_list", lambda name, folder=None: [])
    at = app()
    assert "update_lists.ipynb" in at.error[0].value
