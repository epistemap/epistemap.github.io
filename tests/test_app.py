"""Smoke tests: the whole app runs on made-up OpenAlex data, with no network."""

import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from epistemap import lists
from epistemap.openalex import BudgetExhausted, OpenAlex, OpenAlexUnavailable
from tests import synthetic as syn

APP = str(Path(__file__).parent.parent / "streamlit_app.py")
AUTHORS = syn.authors()
SITE = "https://epistemap.github.io"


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


def tell(at: AppTest, box: str, **event) -> AppTest:
    """What a picker reports: query="text" while typing, picked=id or removed=id on a choice."""
    at.session_state[f"{box}-picker"] = event
    return at.run()


def parts(at: AppTest, name: str) -> list[dict]:
    """What the app sent to each of its own components of one kind, in page order."""
    return [
        json.loads(part.proto.json)
        for part in at.get("bidi_component")
        if part.proto.component_name == name
    ]


def pickers(at: AppTest) -> tuple[dict, dict]:
    topics, institutions = parts(at, "epistemap_picker")
    return topics, institutions


def tables(at: AppTest) -> tuple[dict, dict]:
    researchers, links = parts(at, "epistemap_table")
    return researchers, links


def shared_link(at: AppTest) -> str:
    return at.get("code")[0].proto.code_text


def test_first_visit_shows_two_pickers_and_examples():
    at = app()
    assert not at.exception
    assert at.title[0].value == "epistemap"
    topics, institutions = pickers(at)
    assert (topics["label"], institutions["label"]) == ("Topics", "Institutions (optional)")
    assert "any of them" in topics["hint"]  # several topics widen the map
    assert "one or more" in institutions["hint"]  # several institutions are allowed
    assert at.markdown[1].value == "**Find researchers who share your interests.**"
    steps = at.markdown[3].value
    assert steps.startswith("1. Choose one or more topics.") and "3. Select **Build map**" in steps
    assert not topics["chosen"] and not institutions["chosen"]
    assert not at.multiselect and not at.selectbox and not at.text_input
    assert not at.sidebar.children
    assert at.button(key="build-map").disabled
    assert "Choose at least one topic" in at.caption[0].value
    assert not at.tabs and not at.query_params
    assert [button.label for button in at.button][1:] == [
        "Misinformation and Its Impacts · University of Amsterdam",
        "Misinformation and Its Impacts · University of Oxford",
        "Political Conflict and Governance · worldwide",
    ]
    assert parts(at, "epistemap_host") == [{"site": SITE, "query": ""}]


def test_every_state_links_to_methods_privacy_and_the_data_source():
    for at in (app(), app(topics="T11147", inst="I1")):
        header = at.markdown[0].value
        assert f"{SITE}/methods.html" in header and f"{SITE}/privacy.html" in header
        footer = at.caption[-1].value
        assert "[OpenAlex](https://openalex.org), an open catalogue of research (CC0)" in footer
        assert f"{SITE}/methods.html" in footer and f"{SITE}/privacy.html" in footer
        assert "github.com/epistemap" in footer


def test_an_example_builds_a_map_in_one_click():
    at = app()
    at.button(key="example-0").click().run()
    assert not at.exception
    assert at.session_state["topics"] == ["T11147"]
    assert at.session_state["inst"] == ["I887064364"]
    assert at.query_params == {"topics": "T11147", "inst": "I887064364"}
    assert at.header[0].value == "Misinformation and Its Impacts · University of Amsterdam"
    assert [tab.label for tab in at.tabs] == ["Map", "Researchers", "Connections"]
    assert not at.button(key="build-map").disabled
    assert len(at.button) == 1  # the examples make way for the map
    assert not any(
        "Choose one or more topics" in text.value for text in at.markdown
    )  # and the steps


def test_shared_link_draws_an_institution_map():
    at = app(topics="T11147", inst="I1")
    assert not at.exception
    assert at.title[0].value == "epistemap"  # the title never changes
    topics, institutions = pickers(at)
    assert topics["chosen"] == [{"id": "T11147", "label": "Misinformation and Its Impacts"}]
    assert institutions["chosen"] == [
        {"id": "I1", "label": "University of Example (UoE) · Exampletown, NL"}
    ]
    assert at.header[0].value == "Misinformation and Its Impacts · University of Example"
    assert [tab.label for tab in at.tabs] == ["Map", "Researchers", "Connections"]
    intro = at.tabs[0].markdown[0].value
    assert "Each dot is a researcher" in intro
    assert "does not mean they have worked together" in intro  # said in the open, not tucked away
    guide = at.tabs[0].expander[0]
    assert guide.label == "How to read the map"
    assert "0 (nothing in common) to 1 (the same mix of interests)" in guide.markdown[0].value
    assert "up to 150 researchers" in guide.markdown[0].value
    assert "Select a name" in at.tabs[1].markdown[0].value
    assert "Each row is one line on the map" in at.tabs[2].markdown[0].value

    (payload,) = parts(at, "epistemap_network")
    result_elements = [
        element.type
        for element in at.main
        if element.type in {"popover", "download_button"}
        or (element.type == "bidi_component" and "picker" not in element.proto.component_name)
    ]
    assert result_elements == [
        "popover",
        "bidi_component",  # the map
        "bidi_component",  # researchers
        "download_button",
        "bidi_component",  # links
        "download_button",
        "bidi_component",  # the note to the site, which draws nothing
    ]
    researchers, links = tables(at)
    assert len(researchers["rows"]) == 30  # the one-off authors are left out
    assert researchers["columns"] == [
        "Researcher",
        "Institution",
        "Publications on your topics",
        "Group",
    ]
    assert {row[0][1]: row[0][0] for row in researchers["rows"]} == {
        syn.url(node["id"]): node["name"] for node in payload["nodes"]
    }
    assert all(node["affiliations"] for node in payload["nodes"])
    assert {(item["color"], item["label"]) for item in payload["legend"]} == {
        (node["color"], node["community"]) for node in payload["nodes"]
    }
    assert payload["edges"]
    labels = payload["edge_labels"]
    assert all("Misinformation" not in label for label in labels)
    assert all(0.15 <= score <= 1 and labels[index] for _, _, score, index in payload["edges"])

    # The connections tab says in words what the lines on the map say on hover.
    assert links["columns"] == ["Researcher", "Connected to", "Similarity", "Shared interests"]
    assert links["noun"] == "connection"
    assert len(links["rows"]) == len(payload["edges"])
    scores = [row[2] for row in links["rows"]]
    assert scores == sorted(scores, reverse=True) and links["decimals"][2] == 2
    people = {row[0][1] for row in researchers["rows"]}
    assert all(a[1] in people and b[1] in people and shared for a, b, _, shared in links["rows"])

    assert at.caption[1].value == f"30 researchers · {len(payload['edges'])} connections · 3 groups"
    assert [button.proto.label for button in at.get("download_button")] == [
        "Download researchers (CSV)",
        "Download connections (CSV)",
    ]
    assert at.get("popover")[0].proto.popover.label == "Share"
    link = f"{SITE}/?topics=T11147&inst=I1"
    assert shared_link(at) == link
    assert researchers["scope"] == links["scope"] == link
    assert parts(at, "epistemap_host") == [{"site": SITE, "query": "topics=T11147&inst=I1"}]


def test_typing_suggests_matches_that_are_not_already_chosen():
    at = tell(app(), "topic", query="fake news")  # a keyword, not a name
    assert not at.exception
    topics, _ = pickers(at)
    assert topics["query"] == "fake news"  # echoed, so the browser can drop a late answer
    assert topics["options"] == [
        {
            "id": "T11147",
            "name": "Misinformation and Its Impacts",
            "detail": "Social Sciences (keyword: fake news)",
        }
    ]
    at = tell(at, "topic", picked="T11147")
    at = tell(at, "topic", query="fake news")
    assert not pickers(at)[0]["options"]

    at = tell(at, "institution", query="uoe")  # an acronym
    _, institutions = pickers(at)
    assert [option["id"] for option in institutions["options"]] == ["I1"]
    assert institutions["options"][0]["name"] == "University of Example (UoE)"


def test_build_map_submits_both_filters_together(monkeypatch):
    calls = []

    def fetch(self, topics, institution=None):
        calls.append((topics, institution))
        return (len(AUTHORS), AUTHORS) if institution else AUTHORS

    monkeypatch.setattr(OpenAlex, "authors_at", fetch)
    monkeypatch.setattr(OpenAlex, "authors_worldwide", fetch)
    at = tell(app(), "topic", picked="T11147")
    assert not at.exception
    assert at.session_state["topics"] == ["T11147"]
    at = tell(at, "institution", picked="I887064364")
    at = tell(at, "institution", picked="I1")
    assert at.session_state["inst"] == ["I887064364", "I1"]
    assert [chip["id"] for chip in pickers(at)[1]["chosen"]] == ["I887064364", "I1"]
    assert not at.button(key="build-map").disabled
    assert not at.tabs and not at.query_params and not calls

    at.button(key="build-map").click().run()
    assert not at.exception
    assert calls == [(["T11147"], ("I1", "I887064364"))]
    assert len(tables(at)[0]["rows"]) == 30
    assert at.header[0].value == "Misinformation and Its Impacts · 2 institutions"
    assert at.query_params == {"topics": "T11147", "inst": "I887064364,I1"}
    assert shared_link(at) == f"{SITE}/?topics=T11147&inst=I887064364,I1"


def test_the_browser_cannot_pick_what_the_lists_do_not_have():
    at = tell(app(), "topic", picked="T00000")
    at = tell(at, "institution", picked="https://example.org/I1")
    assert not at.exception
    assert not at.session_state["topics"] and not at.session_state["inst"]
    assert at.button(key="build-map").disabled


def test_a_full_picker_stops_searching(monkeypatch):
    topics = [f"T{n}" for n in range(10)]
    rows = [{**syn.topic_rows()[0], "id": t, "display_name": f"Topic {t}"} for t in topics]
    monkeypatch.setattr(lists, "load_list", lambda name, folder=None: rows)
    at = tell(app(topics=",".join(topics)), "topic", query="topic")
    assert not at.exception
    picker, _ = pickers(at)
    assert len(picker["chosen"]) == 10 and picker["full"] and not picker["options"]
    assert picker["full_text"] == "10 of 10 topics selected. Remove one to add another."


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

    row = next(row for row in tables(at)[0]["rows"] if row[0][1] == profile["id"])
    assert row[1] == "Other University · University of Example"


def test_removing_picks_keeps_the_last_results_until_the_next_build(monkeypatch):
    def unexpected_query(self, topics, institution):
        pytest.fail("OpenAlex should not be queried while editing filters")

    at = app(topics="T11147,T10557", inst="I1,I2")
    previous_tables = tables(at)
    previous_link = shared_link(at)
    assert at.header[0].value == "Misinformation and Its Impacts and 1 more topic · 2 institutions"
    st.cache_data.clear()
    monkeypatch.setattr(OpenAlex, "authors_at", unexpected_query)
    at = tell(at, "topic", removed="T10557")
    assert not at.exception and at.session_state["topics"] == ["T11147"]
    at = tell(at, "institution", removed="I1")
    assert at.session_state["inst"] == ["I2"]
    at = tell(at, "institution", removed="I2")
    assert not at.session_state["inst"]
    assert "still shows your earlier choice" in at.caption[0].value
    assert at.query_params == {"topics": "T11147,T10557", "inst": "I1,I2"}
    assert tables(at) == previous_tables
    assert shared_link(at) == previous_link

    at.button(key="build-map").click().run()
    assert not at.exception
    assert at.query_params == {"topics": "T11147"}
    assert at.header[0].value == "Misinformation and Its Impacts · worldwide"
    assert len(tables(at)[0]["rows"]) == 30
    assert shared_link(at) == f"{SITE}/?topics=T11147"


def test_shared_link_to_an_institution_newer_than_the_list_still_works():
    at = app(topics="T11147", inst="I555")
    assert not at.exception
    assert pickers(at)[1]["chosen"] == [{"id": "I555", "label": "Small place I555"}]
    assert at.header[0].value == "Misinformation and Its Impacts · Small place I555"
    at = tell(at, "topic", picked="T10557")  # a rerun keeps it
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
    assert "no two of them have enough other interests in common" in at.info[0].value
    assert "remove an institution" in at.info[0].value  # what to try next
    assert "OpenAlex" in at.caption[-1].value  # the footer stays


def test_a_search_without_researchers_says_so(monkeypatch):
    monkeypatch.setattr(OpenAlex, "authors_at", lambda self, t, i: (0, []))
    at = app(topics="T11147", inst="I1")

    assert not at.exception and not at.tabs
    assert "No researcher was found with at least 2 publications" in at.info[0].value
    assert "Try a broader topic" in at.info[0].value


@pytest.mark.parametrize(
    ("failure", "said"),
    [
        (BudgetExhausted(3600), "Try again after"),
        (BudgetExhausted(None), "Try again tomorrow"),
        (OpenAlexUnavailable("down"), "Select Build map to try again"),
    ],
)
def test_openalex_trouble_is_explained_without_a_traceback(monkeypatch, failure, said):
    def fail(self, topics, institution):
        raise failure

    monkeypatch.setattr(OpenAlex, "authors_at", fail)
    at = app(topics="T11147", inst="I1")

    assert not at.exception and not at.tabs
    assert said in at.error[0].value
    assert not at.button(key="build-map").disabled  # trying again is one click
    assert "OpenAlex" in at.caption[-1].value


@pytest.mark.parametrize(
    ("secrets", "expected"),
    [
        ({"OTHER": "x"}, "from-the-host"),  # no key in the secrets: the host's variable
        ({"OPENALEX_API_KEY": "from-secrets"}, "from-secrets"),  # the secrets file wins
    ],
)
def test_the_key_comes_from_secrets_or_the_environment(monkeypatch, secrets, expected):
    seen = []
    monkeypatch.setenv("OPENALEX_API_KEY", "from-the-host")

    def fetch(self, topics, institution):
        seen.append(self.api_key == expected)  # never the key itself, in a test report
        return len(AUTHORS), AUTHORS

    monkeypatch.setattr(OpenAlex, "authors_at", fetch)
    at = AppTest.from_file(APP, default_timeout=60)
    at.secrets.update(secrets)  # stands in for .streamlit/secrets.toml, which is not read
    at.query_params.update(topics="T11147", inst="I1")
    at.run()
    assert not at.exception
    assert seen == [True]


def test_missing_lists_say_what_to_do(monkeypatch):
    monkeypatch.setattr(lists, "load_list", lambda name, folder=None: [])
    at = app()
    assert not at.exception
    assert "update_lists.ipynb" in at.error[0].value
    assert not parts(at, "epistemap_picker")
    assert "OpenAlex" in at.caption[-1].value
