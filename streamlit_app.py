"""epistemap: network maps of knowledge clusters, from OpenAlex author records."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

import streamlit as st
from requests.exceptions import RequestException
from streamlit.errors import StreamlitSecretNotFoundError
from streamlit_searchbox import st_searchbox

from epistemap import lists
from epistemap import network as nw
from epistemap.map_view import show_network
from epistemap.openalex import (
    MAX_INSTITUTIONS,
    MAX_TOPICS,
    BudgetExhausted,
    OpenAlex,
    OpenAlexUnavailable,
)
from epistemap.table_view import show_researchers

st.set_page_config(
    page_title="epistemap · Researcher networks", page_icon=":material/hub:", layout="centered"
)
SITE = "https://epistemap.github.io"
DAY = dt.timedelta(days=1)
TOPIC_SUGGESTIONS = 30
# Fixed map settings: users only choose topics and institutions.
MIN_WORKS = 2  # works on the chosen topics, from the person's own OpenAlex record
MAX_NODES = 150  # people on the map, most works on the topics first
LINKS = 5  # each person's most similar colleagues
MIN_SIM = 0.15  # weakest topic similarity drawn as a link


def _api_key() -> str | None:
    try:
        return st.secrets.get("OPENALEX_API_KEY")
    except StreamlitSecretNotFoundError:
        return None


@st.cache_resource
def client() -> OpenAlex:
    return OpenAlex(api_key=_api_key())


# Lists shipped in data/ (searching them costs nothing) and cached OpenAlex calls --
@st.cache_resource(show_spinner="Loading the topic and institution lists...")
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
    with st.spinner("Loading the map..."):
        try:
            graph, has_members = network(tuple(sorted(topics)), tuple(sorted(institutions)))
            return graph, has_members, None
        except BudgetExhausted as error:
            message = "This app has used its daily OpenAlex budget."
            if error.reset_seconds is not None:
                reset_at = dt.datetime.now(dt.UTC) + dt.timedelta(seconds=error.reset_seconds)
                message += f" Try again after {reset_at:%H:%M UTC}."
        except (OpenAlexUnavailable, RequestException):
            message = "OpenAlex could not load this map. Try again in a moment."
    return None, False, message


def institution_ids(value: Sequence[str] | None) -> tuple[str, ...]:
    """Read comma-separated link IDs and lists of IDs from picker or session state."""
    ids = value.split(",") if isinstance(value, str) else value or ()
    unique = dict.fromkeys(
        i for i in ids if i.startswith("I") and i[1:].isascii() and i[1:].isdigit()
    )
    return tuple(unique)[:MAX_INSTITUTIONS]


# Header and the two search boxes ----------------------------------------------
st.title("epistemap")
st.write("")
st.markdown("Find connections across research topics and institutions.")
st.write("")

 (TOPICS, TOPIC_FINDER), (INSTITUTIONS, INST_FINDER) = shipped("topics"), shipped("institutions")
if not TOPICS or not INSTITUTIONS:
    st.error(
        "data/topics.csv or data/institutions.csv is missing: run notebooks/update_lists.ipynb."
    )
    st.stop()

params = st.query_params
if "topics" not in st.session_state:  # a shared link fills in the picks on first load
    linked_topics = dict.fromkeys(t for t in params.get("topics", "").split(",") if t in TOPICS)
    st.session_state["topics"] = list(linked_topics)[:MAX_TOPICS]
    linked_institutions = institution_ids(params.get("inst"))
    st.session_state["inst"] = list(linked_institutions)
    st.session_state["extra_inst"] = {
        i: {"display_name": name_of(i)} for i in linked_institutions if i not in INSTITUTIONS
    }
elif not isinstance(st.session_state["inst"], list):
    st.session_state["inst"] = list(institution_ids(st.session_state["inst"]))
st.session_state.setdefault(
    "submitted_scope", (tuple(st.session_state["topics"]), tuple(st.session_state["inst"]))
)


def inst_label(i: str) -> str:
    row = INSTITUTIONS.get(i) or st.session_state.get("extra_inst", {}).get(i)
    return lists.institution_label(row) if row else i


def find_topics(term: str) -> list[tuple[str, str]]:
    chosen = st.session_state["topics"]
    if len(chosen) >= MAX_TOPICS:
        return []
    return TOPIC_FINDER.find(term, limit=TOPIC_SUGGESTIONS, exclude=frozenset(chosen))


def find_institutions(term: str) -> list[tuple[str, str]]:
    chosen = st.session_state["inst"]
    if len(chosen) >= MAX_INSTITUTIONS:
        return []
    return INST_FINDER.find(term, exclude=frozenset(chosen))


BOX_STYLE = {"searchbox": {"option": {"highlightColor": "#eeeeee"}}}


def search_box(
    search, key: str, label: str, placeholder: str, *, help: str | None = None
) -> str | None:
    """One box: type, pick a suggestion. Returns the pick once, then starts empty again."""
    picked = st_searchbox(
        search, key=key, label=label, placeholder=placeholder, help=help,
        rerun_scope="fragment",  # typing reruns only the boxes, not the map
        style_overrides=BOX_STYLE,
    )  # fmt: skip
    if picked:
        del st.session_state[key]  # the next run draws a fresh, empty box
    return picked or None


def remove_chip(options: list[str], label, key: str) -> str | None:
    """The picks as chips under a box; clicking one returns it, to remove it."""
    if not options:
        return None
    return st.pills(
        key, options, format_func=lambda o: f"{label(o)}  :material/close:",
        key=f"{key}-{'-'.join(options)}", label_visibility="collapsed", wrap=True,
    )  # fmt: skip


@st.fragment
def pickers() -> None:
    chosen = st.session_state["topics"]
    topic_placeholder = "Search by name or keyword"
    if len(chosen) >= MAX_TOPICS:
        topic_placeholder = f"{MAX_TOPICS} topics selected"
    picked = search_box(
        find_topics,
        "topic_box",
        "1. Choose topics",
        topic_placeholder,
        help=f"Up to {TOPIC_SUGGESTIONS} suggestions. Type more letters to narrow your search.",
    )
    if picked or (dropped := remove_chip(chosen, lambda t: TOPICS[t]["display_name"], "t")):
        st.session_state["topics"] = (
            [*chosen, picked] if picked else [t for t in chosen if t != dropped]
        )
        st.rerun()

    chosen = st.session_state["inst"]
    institution_placeholder = "Search by name, acronym, or city"
    if len(chosen) >= MAX_INSTITUTIONS:
        institution_placeholder = f"{MAX_INSTITUTIONS} institutions selected"
    picked = search_box(
        find_institutions,
        "inst_box",
        "2. Choose institutions (optional)",
        institution_placeholder,
        help="Choose one or more institutions, or leave empty to search worldwide.",
    )
    if picked in INSTITUTIONS and picked not in chosen and len(chosen) < MAX_INSTITUTIONS:
        st.session_state["inst"] = [*chosen, picked]
        st.rerun()
    if dropped := remove_chip(chosen, inst_label, "i"):
        st.session_state["inst"] = [i for i in chosen if i != dropped]
        st.rerun()


with st.container(border=True, gap="small"):
    pickers()
    draft = (tuple(st.session_state["topics"]), tuple(st.session_state["inst"]))
    if st.button("Build map", key="build-map", type="primary", disabled=not draft[0]):
        st.session_state["submitted_scope"] = draft
        st.session_state.pop("map_result", None)
topics, submitted_institutions = st.session_state["submitted_scope"]
institutions = institution_ids(submitted_institutions)

if not topics:
    st.query_params.clear()
    st.stop()

if draft != (topics, institutions):
    st.caption("Showing results from your last build.")

share = {
    key: v for key, v in {"topics": ",".join(topics), "inst": ",".join(institutions)}.items() if v
}
if dict(st.query_params) != share:
    st.query_params.from_dict(share)

if "map_result" not in st.session_state:
    st.session_state["map_result"] = load_map(topics, institutions)
graph, has_members, error = st.session_state["map_result"]
if error:
    st.error(error)
    st.stop()

if graph.number_of_nodes() == 0:
    reason = (
        "The search found matching researchers, but no pair shared enough in their other topics "
        "to draw a line."
        if has_members
        else f"The search found no researchers with at least {MIN_WORKS} works on those topics."
    )
    st.info(f"{reason} Edit the filters and build the map again.")
    st.stop()

link = f"{SITE}/?" + "&".join(f"{key}={value}" for key, value in share.items())
map_tab, data_tab = st.tabs(["Map", "Data"])
with map_tab:
    st.markdown(
        "Each dot is a researcher. Larger dots show more works on your selected topics. "
        "Lines link researchers with similar interests beyond those topics."
    )
    with st.expander("How to read the map", icon=":material/info:"):
        st.markdown(
            "**Similarity** measures how closely two researchers’ other topics line up. "
            "The score runs from 0 (no weighted overlap) to 1 (the same weighted topic mix). "
            "Topics shared by fewer researchers carry more weight. To check for collaboration, "
            "look for joint publications in their profiles.\n\n"
            "**Colors** show groups with similar research interests. The legend names the groups "
            "by their most distinctive topics and fields.\n\n"
            "The map and table include researchers connected by at least one line."
        )
    show_network(graph, link)

researchers_table = nw.node_table(graph)
table = researchers_table.drop(columns="openalex").rename(
    columns={
        "label": "Researcher",
        "affiliations": "Affiliation",
        "works_on_theme": "Works on topics",
        "community_label": "Community",
    }
)
with data_tab:
    st.markdown(
        "Select a name to open the researcher’s OpenAlex profile. "
        "Affiliations come from the latest year in which their publications listed an institution."
    )
    show_researchers(table, researchers_table["openalex"], link)

with st.container(horizontal=True):
    st.download_button(
        "Download CSV",
        table.to_csv(index=False).encode("utf-8-sig"),
        file_name="epistemap-researchers.csv",
        mime="text/csv",
        icon=":material/download:",
        on_click="ignore",
    )
    with st.popover("Share results", icon=":material/share:"):
        st.code(link, language=None, wrap_lines=True)
