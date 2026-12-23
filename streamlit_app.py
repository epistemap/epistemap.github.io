"""epistemap: maps of researchers who share interests, from OpenAlex author records."""

from __future__ import annotations

import datetime as dt
import os
from collections.abc import Sequence

import networkx as nx
import streamlit as st
from requests.exceptions import RequestException
from streamlit.errors import StreamlitSecretNotFoundError

from epistemap import lists
from epistemap import network as nw
from epistemap.host import tell_site
from epistemap.map_view import show_network
from epistemap.openalex import (
    MAX_INSTITUTIONS,
    MAX_TOPICS,
    BudgetExhausted,
    OpenAlex,
    OpenAlexUnavailable,
)
from epistemap.picker import picker, updated
from epistemap.table_view import show_table

st.set_page_config(
    page_title="Epistemap · Researcher network maps", page_icon=":material/hub:", layout="wide"
)
SITE = "https://epistemap.github.io"
METHODS = "https://github.com/epistemap/epistemap.github.io#readme"  # the README explains it all
DATA = "https://openalex.org"
PAGE_WIDTH = 1040  # the centred column, in pixels
TEXT_WIDTH = 760  # running text stays at a readable line length
DAY = dt.timedelta(days=1)
TOPIC_SUGGESTIONS = 30
# Fixed map settings: users only choose topics and institutions.
MIN_WORKS = 2  # works on the chosen topics, from the person's own OpenAlex record
MAX_NODES = 150  # people on the map, most works on the topics first
LINKS = 5  # each person's most similar colleagues
MIN_SIM = 0.15  # weakest topic similarity drawn as a link


def _api_key() -> str | None:
    """From .streamlit/secrets.toml, or the environment where the host sets variables."""
    try:
        key = st.secrets.get("OPENALEX_API_KEY")
    except StreamlitSecretNotFoundError:
        key = None
    return key or os.environ.get("OPENALEX_API_KEY")


@st.cache_resource
def client() -> OpenAlex:
    return OpenAlex(api_key=_api_key())


# Lists shipped in data/ (searching them costs nothing) and cached OpenAlex calls --
@st.cache_resource(show_spinner="Loading the topic and institution lists…")
def shipped(name: str) -> tuple[dict[str, dict], lists.Finder]:
    """{id: row} and the search over it, shared by all visitors. Never modify them."""
    rows = lists.load_list(name)
    finder = lists.topic_finder if name == "topics" else lists.institution_finder
    return {row["id"]: row for row in rows}, finder(rows)


@st.cache_data(ttl=30 * DAY, show_spinner=False)
def name_of(entity_id: str) -> str:
    try:
        return client().entity(entity_id)["display_name"]  # free
    except Exception:  # a mistyped ID in a shared link should not break the page
        return entity_id


@st.cache_data(ttl=7 * DAY, max_entries=500, show_spinner=False)
def researchers(topics: tuple[str, ...], institutions: tuple[str, ...]) -> list[dict]:
    if institutions:  # $0.0001 per 200 people
        _, authors = client().authors_at(list(topics), institutions)
        return authors
    return client().authors_worldwide(list(topics))  # $0.0003


@st.cache_data(ttl=7 * DAY, max_entries=500, show_spinner=False)
def network(topics: tuple[str, ...], institutions: tuple[str, ...]):
    authors = researchers(topics, institutions)
    topic_ids = set(topics)
    members = nw.select_members(authors, topic_ids, MIN_WORKS, max_nodes=MAX_NODES)
    return nw.build_graph(members, topic_ids, k=LINKS, min_sim=MIN_SIM), bool(members)


def load_map(topics: tuple[str, ...], institutions: tuple[str, ...]):
    """(graph, whether anyone qualified, None), or (None, False, (title, what to do))."""
    with st.spinner("Building the map from OpenAlex…"):
        try:
            graph, has_members = network(tuple(sorted(topics)), tuple(sorted(institutions)))
            return graph, has_members, None
        except BudgetExhausted as error:
            title = "Today’s data limit is reached"
            message = "Epistemap can fetch only so much from OpenAlex each day."
            if error.reset_seconds is not None:
                reset_at = dt.datetime.now(dt.UTC) + dt.timedelta(seconds=error.reset_seconds)
                message += f" Try again after {reset_at:%H:%M} UTC."
            else:
                message += " Try again tomorrow."
        except (OpenAlexUnavailable, RequestException):
            title = "OpenAlex did not respond"
            message = (
                "OpenAlex, where the data comes from, did not answer. Select Build map to try "
                "again in a moment."
            )
    return None, False, (title, message)


def institution_ids(value: Sequence[str] | None) -> tuple[str, ...]:
    """Read comma-separated link IDs and lists of IDs from picker or session state."""
    ids = value.split(",") if isinstance(value, str) else value or ()
    unique = dict.fromkeys(
        i for i in ids if i.startswith("I") and i[1:].isascii() and i[1:].isdigit()
    )
    return tuple(unique)[:MAX_INSTITUTIONS]


# The lists, and what a visitor has chosen ----------------------------------------
(TOPICS, TOPIC_FINDER), (INSTITUTIONS, INST_FINDER) = shipped("topics"), shipped("institutions")


def topic_name(t: str) -> str:
    return TOPICS[t]["display_name"] if t in TOPICS else t


def inst_name(i: str) -> str:
    """An institution newer than the shipped list is named from OpenAlex."""
    return INSTITUTIONS[i]["display_name"] if i in INSTITUTIONS else name_of(i)


def inst_label(i: str) -> str:
    return lists.institution_label(INSTITUTIONS[i]) if i in INSTITUTIONS else name_of(i)


def find_topics(term: str) -> list[tuple[str, str]]:
    chosen = frozenset(st.session_state["topics"])
    return TOPIC_FINDER.find(term, limit=TOPIC_SUGGESTIONS, exclude=chosen)


def find_institutions(term: str) -> list[tuple[str, str]]:
    return INST_FINDER.find(term, exclude=frozenset(st.session_state["inst"]))


@st.fragment
def pickers() -> None:
    """Typing reruns only these two fields; a pick or a removal reruns the page."""
    topic_column, institution_column = st.columns(2, gap="medium")
    with topic_column:
        topics = st.session_state["topics"]
        picked, removed = picker(
            "topic-picker",
            label="Topics",
            hint="Type a research area or keyword. More topics widen the map.",
            placeholder="Search topics",
            noun="topic",
            chosen=[(t, topic_name(t)) for t in topics],
            search=find_topics,
            limit=MAX_TOPICS,
            min_chars=TOPIC_FINDER.min_chars,
        )
        new_topics = updated(
            topics, picked=picked, removed=removed, allowed=TOPICS, limit=MAX_TOPICS
        )
    with institution_column:
        institutions = st.session_state["inst"]
        picked, removed = picker(
            "institution-picker",
            label="Institutions (optional)",
            hint="Add one or more, or leave empty to look worldwide.",
            placeholder="Search institutions",
            noun="institution",
            chosen=[(i, inst_label(i)) for i in institutions],
            search=find_institutions,
            limit=MAX_INSTITUTIONS,
            min_chars=INST_FINDER.min_chars,
        )
        new_institutions = updated(
            institutions,
            picked=picked,
            removed=removed,
            allowed=INSTITUTIONS,
            limit=MAX_INSTITUTIONS,
        )
    if (new_topics, new_institutions) != (topics, institutions):
        st.session_state["topics"], st.session_state["inst"] = new_topics, new_institutions
        st.rerun()


def build_map() -> None:
    """Runs before the page is drawn again, so the button and the map agree."""
    st.session_state["submitted_scope"] = (
        tuple(st.session_state["topics"]),
        tuple(st.session_state["inst"]),
    )
    st.session_state.pop("map_result", None)


# The results -----------------------------------------------------------------------
def scope_title(topics: Sequence[str], institutions: Sequence[str]) -> str:
    """'Misinformation and Its Impacts · University of Amsterdam'."""
    what = topic_name(topics[0])
    if len(topics) > 1:
        what += f" and {len(topics) - 1} more topic{'s' if len(topics) > 2 else ''}"
    if not institutions:
        return f"{what} · worldwide"
    where = inst_name(institutions[0]) if len(institutions) == 1 else ""
    return f"{what} · {where or f'{len(institutions)} institutions'}"


def counted(n: int, noun: str, plural: str | None = None) -> str:
    return f"{n:,} {noun if n == 1 else plural or noun + 's'}"


def results(topics: tuple[str, ...], institutions: tuple[str, ...], link: str) -> None:
    if "map_result" not in st.session_state:
        st.session_state["map_result"] = load_map(topics, institutions)
    graph, has_members, error = st.session_state["map_result"]
    if error:
        title, message = error
        st.error(message, title=title, icon=":material/cloud_off:")
        return
    if graph.number_of_nodes() == 0:
        reason = (
            "There are researchers on these topics, but no two of them have enough other "
            "interests in common to connect."
            if has_members
            else f"No researcher was found with at least {MIN_WORKS} publications on these topics."
        )
        advice = "Try a broader topic or add more topics"
        advice += ", or remove an institution." if institutions else "."
        st.info(f"{reason} {advice}", title="No map for this selection", icon=":material/info:")
        return

    heading = st.container(gap=None)
    with heading.container(horizontal=True, vertical_alignment="center"):
        st.header(scope_title(topics, institutions), anchor=False)
        with st.popover("Share", icon=":material/link:"):
            st.markdown("**Link to this map**")
            st.code(link, language=None, wrap_lines=True)
    groups = len({group for _, group in graph.nodes(data="community")})
    heading.caption(
        f"{counted(graph.number_of_nodes(), 'researcher')} · "
        f"{counted(graph.number_of_edges(), 'connection')} · "
        f"{counted(groups, 'group')}"
    )

    map_tab, people_tab, links_tab = st.tabs(["Map", "Researchers", "Connections"])
    with map_tab:
        st.caption(
            "Each dot is a researcher; larger dots have more publications on your topics. A line "
            "joins two people with similar interests, who may never have worked together. Select "
            "a dot to see that person’s closest matches.",
            width=TEXT_WIDTH,
        )
        show_network(graph, link)
    with people_tab:
        show_people(graph, link)
    with links_tab:
        show_links(graph, link)


def show_people(graph: nx.Graph, link: str) -> None:
    people = nw.node_table(graph)
    show_table(
        "researcher-table",
        caption="Researchers on the map",
        noun="researcher",
        placeholder="Name, institution, or group",
        columns=["Researcher", "Institution", "Publications on your topics", "Group"],
        widths=["12rem", "14rem", "9rem", None],
        rows=[
            ((name, profile), affiliations, int(works), community)
            for name, profile, affiliations, works, community in people[
                ["label", "openalex", "affiliations", "works_on_theme", "community_label"]
            ].itertuples(index=False, name=None)
        ],
        sort_by="Publications on your topics",
        scope=link,
    )
    csv = people.rename(
        columns={
            "label": "Researcher",
            "openalex": "OpenAlex page",
            "affiliations": "Institution",
            "works_on_theme": "Publications on selected topics",
            "community_label": "Group",
        }
    )
    st.download_button(
        "Download researchers (CSV)",
        csv.to_csv(index=False).encode("utf-8-sig"),
        file_name="epistemap-researchers.csv",
        mime="text/csv",
        icon=":material/download:",
        key="download-researchers",
        on_click="ignore",
    )


def show_links(graph: nx.Graph, link: str) -> None:
    links = nw.edge_table(graph)
    st.caption(
        "One row for each line on the map. Similarity runs from 0 (nothing in common) to 1 (the "
        "same interests).",
        width=TEXT_WIDTH,
    )
    show_table(
        "link-table",
        caption="Connections between researchers on the map",
        noun="connection",
        placeholder="Name or shared interest",
        columns=["Researcher", "Connected to", "Similarity", "Shared interests"],
        widths=["12rem", "12rem", "7rem", None],
        rows=[
            ((name, profile), (other, other_profile), float(similarity), shared)
            for name, profile, other, other_profile, similarity, shared in links.itertuples(
                index=False, name=None
            )
        ],
        sort_by="Similarity",
        scope=link,
        decimals=[None, None, 2, None],
    )
    csv = links.rename(
        columns={
            "researcher_a": "Researcher A",
            "openalex_a": "OpenAlex A",
            "researcher_b": "Researcher B",
            "openalex_b": "OpenAlex B",
            "similarity": "Similarity",
            "shared": "Shared interests",
        }
    )
    st.download_button(
        "Download connections (CSV)",
        csv.to_csv(index=False).encode("utf-8-sig"),
        file_name="epistemap-connections.csv",
        mime="text/csv",
        icon=":material/download:",
        key="download-links",
        on_click="ignore",
    )


# The page ----------------------------------------------------------------------------
query = ""
with st.container(horizontal_alignment="center"), st.container(width=PAGE_WIDTH):
    with st.container(
        horizontal=True, horizontal_alignment="distribute", vertical_alignment="bottom"
    ):
        st.title("epistemap", anchor=False, width="content")
        st.markdown(f"[Methods]({METHODS})&emsp;[Data]({DATA})", width="content")
    with st.container(gap="medium"):
        st.markdown(
            "**Find researchers who share your interests, across disciplines and universities**",
            width=TEXT_WIDTH,
        )
        st.markdown(
            "Pick a topic to see who works on it, at your university or worldwide, and whose "
            "interests overlap.",
            width=TEXT_WIDTH,
        )
    st.space("small")

    if not TOPICS or not INSTITUTIONS:
        st.error(
            "data/topics.csv or data/institutions.csv is missing: run "
            "notebooks/update_lists.ipynb.",
            title="The topic and institution lists are missing",
            icon=":material/error:",
        )
    else:
        if "topics" not in st.session_state:  # a shared link fills in the picks on first load
            linked = dict.fromkeys(
                t for t in st.query_params.get("topics", "").split(",") if t in TOPICS
            )
            st.session_state["topics"] = list(linked)[:MAX_TOPICS]
        if "inst" not in st.session_state:
            st.session_state["inst"] = list(institution_ids(st.query_params.get("inst")))
        st.session_state.setdefault(
            "submitted_scope", (tuple(st.session_state["topics"]), tuple(st.session_state["inst"]))
        )

        pickers()
        draft = (tuple(st.session_state["topics"]), tuple(st.session_state["inst"]))
        if not draft[0] and st.session_state["submitted_scope"][0]:
            st.session_state["submitted_scope"] = ((), ())  # no topic left: nothing to show
            st.session_state.pop("map_result", None)
        topics, submitted_institutions = st.session_state["submitted_scope"]
        institutions = institution_ids(submitted_institutions)
        changed = draft != (topics, institutions)
        with st.container(horizontal=True, vertical_alignment="center"):
            st.button(
                "Build map",
                key="build-map",
                type="primary" if changed else "secondary",  # dark while there is something to do
                disabled=not draft[0],
                on_click=build_map,
            )
            if not draft[0]:
                st.caption("Choose at least one topic.")
            elif topics and changed:
                st.caption("Select Build map to update the map below.")

        share = {"topics": ",".join(topics), "inst": ",".join(institutions)}
        share = {name: ids for name, ids in share.items() if ids}
        if dict(st.query_params) != share:
            st.query_params.from_dict(share)
        query = "&".join(f"{name}={ids}" for name, ids in share.items())
        if topics:
            st.space("small")
            with st.skeleton(height=560):
                results(topics, institutions, f"{SITE}/?{query}")
tell_site(SITE, query)
