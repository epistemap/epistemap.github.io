"""Turn OpenAlex author records into a researcher network.

Who is on the map: people with the chosen topics among their top topics (the API filter
does this), at the institution now (also the filter), with at least `min_works` works
on those topics, counted from their own record.

How they link: each person's other top topics, plus those topics' subfields at half
weight, as TF-IDF vectors. Each person keeps their k most similar colleagues above a
minimum cosine similarity. Then Louvain communities and a ForceAtlas2 layout.
"""

from __future__ import annotations

import math
from collections import Counter

import networkx as nx
import numpy as np
import pandas as pd

from epistemap.openalex import short_id

# Calm palette: slate blue, teal, ochre, burgundy. Checked with a colour-vision validator
# (every pair, light background, including protan/deutan/tritan simulation); a fifth hue
# would fail, so communities 5+ fold into grey. The grey is the lightest that still has 3:1
# contrast against a white page.
COMMUNITY_COLORS = ["#286096", "#219a8e", "#ae7b28", "#944561"]
OTHER_COLOR = "#8e949b"
ISOLATE_COLOR = "#d5dade"
EDGE_COLOR = "#c6c6c6"


def works_on(author: dict, topic_ids: set[str]) -> int:
    """The author's works on the chosen topics, from the counts in their own record."""
    return sum(
        int(t.get("count") or 0)
        for t in author.get("topics") or []
        if short_id(t.get("id")) in topic_ids
    )


def select_members(
    authors: list[dict], topic_ids: set[str], min_works: int = 2, max_nodes: int = 150
) -> list[dict]:
    """People with >= min_works works on the topics, most works first, at most max_nodes."""
    keep = []
    seen = set()
    for a in authors:
        aid = short_id(a.get("id"))
        n = works_on(a, topic_ids)
        if aid and aid not in seen and n >= min_works:
            seen.add(aid)
            keep.append({**a, "works_on_theme": n})
    keep.sort(key=lambda a: (-a["works_on_theme"], a.get("display_name") or ""))
    return keep[:max_nodes]


def topic_profiles(
    members: list[dict], exclude: set[str], subfield_weight: float = 0.5
) -> tuple[list[Counter], dict[str, str]]:
    """One Counter per person: their other top topics ('T:') and subfields ('S:')."""
    profiles, names = [], {}
    for a in members:
        v: Counter = Counter()
        for t in a.get("topics") or []:
            tid = short_id(t.get("id"))
            if not tid or tid in exclude:
                continue
            c = float(t.get("count") or 1)
            v["T:" + tid] += c
            names["T:" + tid] = t.get("display_name") or tid
            sub = t.get("subfield") or {}
            sid = short_id(sub.get("id"))
            if sid and subfield_weight > 0:
                v["S:" + sid] += subfield_weight * c
                names["S:" + sid] = sub.get("display_name") or sid
        profiles.append(v)
    return profiles, names


def similarity(profiles: list[Counter]) -> tuple[np.ndarray, np.ndarray, dict[str, int]]:
    """Cosine similarity of TF-IDF vectors. Returns (S, X, column index)."""
    col = {k: i for i, k in enumerate(sorted({k for v in profiles for k in v}))}
    X = np.zeros((len(profiles), len(col)))
    for r, v in enumerate(profiles):
        total = sum(v.values()) or 1.0
        for k, c in v.items():
            X[r, col[k]] = c / total
    df = (X > 0).sum(axis=0)
    X = X * np.log(len(profiles) / np.maximum(df, 1))  # a topic everyone has says nothing
    norms = np.linalg.norm(X, axis=1, keepdims=True)
    X = np.divide(X, norms, out=np.zeros_like(X), where=norms > 0)
    S = X @ X.T
    np.fill_diagonal(S, 0.0)
    return S, X, col


def build_graph(
    members: list[dict],
    topic_ids: set[str],
    *,
    k: int = 5,
    min_sim: float = 0.15,
    hide_isolates: bool = True,
) -> nx.Graph:
    """members: output of select_members. Links come from topics other than topic_ids."""
    ids = [short_id(a["id"]) for a in members]
    profiles, names = topic_profiles(members, exclude=topic_ids)
    S, X, col = similarity(profiles)
    label_of = {c: key for key, c in col.items()}

    def top_themes(weights: np.ndarray, n: int) -> list[str]:
        order = np.argsort(-weights)[:n]
        return [names.get(label_of[c], label_of[c]) for c in order if weights[c] > 0]

    G = nx.Graph()
    top = max([a["works_on_theme"] for a in members] + [1])
    for a, aid in zip(members, ids, strict=True):
        affiliations = dict.fromkeys(
            inst["display_name"]
            for inst in (a.get("last_known_institutions") or [])
            if inst and inst.get("display_name")
        )
        G.add_node(
            aid,
            label=a.get("display_name") or aid,
            works_on_theme=int(a["works_on_theme"]),
            affiliations=" · ".join(affiliations),
            openalex=f"https://openalex.org/{aid}",
            size=round(3 + 12 * math.sqrt(a["works_on_theme"] / top), 2),
        )

    for i in range(len(ids)):
        for j in np.argsort(-S[i])[:k]:
            s = float(S[i, j])
            if s <= 0 or s < min_sim:
                break  # sorted, so the rest are weaker
            if not G.has_edge(ids[i], ids[j]):
                G.add_edge(
                    ids[i],
                    ids[j],
                    weight=round(s, 4),
                    size=round(0.5 + 2.5 * s, 2),
                    color=EDGE_COLOR,
                    shared="; ".join(top_themes(X[i] * X[j], 3)),
                )

    isolates = [n for n in G if G.degree(n) == 0]
    if hide_isolates:
        G.remove_nodes_from(isolates)
        isolates = []

    # Communities, largest first, labelled by their most distinctive topics.
    row = {aid: r for r, aid in enumerate(ids)}
    linked = G.subgraph([n for n in G if G.degree(n) > 0])
    comms = sorted(
        nx.community.louvain_communities(linked, weight="weight", seed=42)
        if linked.number_of_edges()
        else [],
        key=len,
        reverse=True,
    )
    for c_idx, group in enumerate(comms, start=1):
        label = " / ".join(top_themes(X[[row[m] for m in group]].sum(axis=0), 2))
        color = COMMUNITY_COLORS[c_idx - 1] if c_idx <= len(COMMUNITY_COLORS) else OTHER_COLOR
        for m in group:
            G.nodes[m].update(
                community=c_idx, community_label=label or f"Group {c_idx}", color=color
            )
    for n in isolates:
        G.nodes[n].update(community=0, community_label="No strong link", color=ISOLATE_COLOR)

    # Gephi-style layout with a fixed seed: the same query always gives the same picture.
    pos = (
        nx.forceatlas2_layout(linked, weight="weight", seed=42, max_iter=300, strong_gravity=True)
        if len(linked)
        else {}
    )
    pos = _declutter(pos)
    radius = max([math.hypot(*p) for p in pos.values()] + [1.0]) * 1.15
    for t, n in enumerate(isolates):  # park unlinked researchers on an outer ring
        angle = 2 * math.pi * t / max(len(isolates), 1)
        pos[n] = (radius * math.cos(angle), radius * math.sin(angle))
    for n, (x, y) in pos.items():
        G.nodes[n].update(x=float(x), y=float(y))
    return G


def _declutter(pos: dict, min_frac: float = 0.03, passes: int = 30) -> dict:
    """Push apart nodes that sit on top of each other (people with identical profiles)."""
    if len(pos) < 2:
        return pos
    keys = list(pos)
    P = np.array([pos[k] for k in keys], dtype=float)
    r = min_frac * (np.linalg.norm(P.max(0) - P.min(0)) or 1.0)
    rng = np.random.default_rng(42)
    off = ~np.eye(len(P), dtype=bool)
    for _ in range(passes):
        D = P[:, None, :] - P[None, :, :]
        dist = np.linalg.norm(D, axis=2)
        close = (dist < r) & off
        if not close.any():
            break
        rand = rng.normal(size=D.shape)
        rand /= np.linalg.norm(rand, axis=2, keepdims=True)
        dirs = np.where(dist[..., None] > 1e-9, D / np.maximum(dist, 1e-9)[..., None], rand)
        P += ((close * (r - dist) / 2)[..., None] * dirs).sum(axis=1)
    return {k: (float(x), float(y)) for k, (x, y) in zip(keys, P, strict=True)}


def node_table(G: nx.Graph) -> pd.DataFrame:
    columns = ["label", "openalex", "affiliations", "works_on_theme", "community_label"]
    table = pd.DataFrame((data for _, data in G.nodes(data=True)), columns=columns)
    return table.sort_values("works_on_theme", ascending=False, kind="stable")


def edge_table(G: nx.Graph) -> pd.DataFrame:
    """One row per link, strongest first: who is similar to whom, and on what."""
    rows = [
        {
            "researcher_a": G.nodes[a]["label"],
            "openalex_a": G.nodes[a]["openalex"],
            "researcher_b": G.nodes[b]["label"],
            "openalex_b": G.nodes[b]["openalex"],
            "similarity": round(float(edge["weight"]), 2),
            "shared": edge["shared"].replace("; ", " · "),
        }
        for a, b, edge in G.edges(data=True)
    ]
    columns = ["researcher_a", "openalex_a", "researcher_b", "openalex_b", "similarity", "shared"]
    table = pd.DataFrame(rows, columns=columns)
    return table.sort_values("similarity", ascending=False, kind="stable")
