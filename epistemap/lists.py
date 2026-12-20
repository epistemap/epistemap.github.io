"""The topic and institution lists shipped with the app, and the search boxes over them.

data/topics.csv holds every OpenAlex topic and data/institutions.csv every institution
with at least one work. notebooks/update_lists.ipynb downloads both (about 700 calls,
under $0.10) and writes data/lists.json with the date. Typing in a search box only reads
these files, so searching costs no API calls.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections.abc import Callable
from heapq import nsmallest
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
COLUMNS = {
    "topics": ["id", "display_name", "field", "subfield", "keywords", "description",
               "works_count"],
    "institutions": ["id", "display_name", "acronyms", "alternatives", "city",
                     "country_code", "works_count"],
}  # fmt: skip
# A refreshed list is refused if one of these is missing or it shrank by more than 10%.
MUST_HAVE = {
    "topics": ["T11147", "T10070"],  # misinformation; political conflict
    "institutions": ["I887064364", "I40120149"],  # Amsterdam; Oxford
}
MIN_SHARE_KEPT = 0.9


# Files -----------------------------------------------------------------------
def load_list(name: str, folder: Path = DATA) -> list[dict]:
    """Rows of data/<name>.csv, most works first; [] if the file is missing."""
    path = folder / f"{name}.csv"
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return [{**row, "works_count": int(row["works_count"] or 0)} for row in csv.DictReader(f)]


def save_list(name: str, rows: list[dict], folder: Path = DATA) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS[name], extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def load_info(folder: Path = DATA) -> dict:
    """data/lists.json: when the lists were downloaded, their sizes and the cost."""
    path = folder / "lists.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_info(info: dict, folder: Path = DATA) -> Path:
    path = folder / "lists.json"
    path.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    return path


# Refreshing the lists (used by notebooks/update_lists.ipynb) ---------------------
def compare(old: list[dict], new: list[dict]) -> dict:
    """What changed between two versions of a list."""
    before = {r["id"]: r["display_name"] for r in old}
    after = {r["id"]: r["display_name"] for r in new}
    return {
        "before": len(before),
        "after": len(after),
        "added": [i for i in after if i not in before],
        "removed": [i for i in before if i not in after],
        "renamed": [(i, before[i], now) for i, now in after.items() if before.get(i, now) != now],
    }


def problems(name: str, old: list[dict], new: list[dict]) -> list[str]:
    """Reasons not to save a freshly downloaded list; [] if it looks complete."""
    found = []
    ids = [r["id"] for r in new]
    if len(set(ids)) != len(ids):
        found.append(f"{name}: {len(ids) - len(set(ids))} duplicate ids")
    if any(not str(r["display_name"]).strip() for r in new):
        found.append(f"{name}: rows without a name")
    missing = [i for i in MUST_HAVE[name] if i not in set(ids)]
    if missing:
        found.append(f"{name}: missing {', '.join(missing)}")
    if old and len(new) < MIN_SHARE_KEPT * len(old):
        found.append(f"{name}: {len(new):,} rows, down from {len(old):,} (an incomplete download?)")
    return found


def describe(name: str, change: dict, examples: int = 5) -> str:
    lines = [
        f"{name}: {change['before']:,} -> {change['after']:,} "
        f"(+{len(change['added']):,} new, -{len(change['removed']):,} gone, "
        f"{len(change['renamed']):,} renamed)"
    ]
    for kind in ("added", "removed"):
        if change[kind]:
            lines.append(f"  {kind}: " + ", ".join(change[kind][:examples]))
    for i, was, now in change["renamed"][:examples]:
        lines.append(f"  renamed {i}: {was} -> {now}")
    return "\n".join(lines)


# Search ------------------------------------------------------------------------
def normalise(text: str) -> str:
    """Lower case, no accents or punctuation: 'Universität Wien' -> 'universitat wien'."""
    text = unicodedata.normalize("NFKD", str(text).casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"['’`]", "", text)  # King's -> kings
    return " ".join(re.sub(r"\W+", " ", text).split())


def _split(cell: str) -> list[str]:
    return [p.strip() for p in str(cell or "").split(";") if p.strip()]


class Finder:
    """Type-ahead search over a shipped list, run on each keystroke; no API calls.

    names(row) gives the name-like texts (the name, acronyms); extras(row) gives the
    other texts it may match, as (kind, text) pairs, with kinds listed most telling
    first. Name matches come first, with exact words ranked ahead of partial words.
    Ties keep the list order (most works first).
    """

    def __init__(
        self,
        rows: list[dict],
        names: Callable[[dict], list[str]],
        extras: Callable[[dict], list[tuple[str, str]]],
        kinds: list[str],
        label: Callable[[dict, str | None, str | None], str],
        *,
        min_chars: int = 2,
    ) -> None:
        self.rows, self.kinds, self.label = rows, kinds, label
        self.min_chars = min_chars
        self.names, self.extras, self.text = [], [], []
        for row in rows:
            ns = [normalise(n) for n in names(row) if n]
            xs = [(k, t, normalise(t)) for k, t in extras(row) if t]
            self.names.append(ns)
            self.extras.append(xs)
            self.text.append(" " + " ".join(ns + [x[2] for x in xs]))

    def find(
        self, term: str, limit: int = 10, exclude: frozenset[str] = frozenset()
    ) -> list[tuple[str, str]]:
        """Rank word-prefix matches, checking titles only for a one-character query."""
        q = normalise(term)
        if len(q) < self.min_chars:
            return []
        words = [f" {w}" for w in q.split()]
        if len(q) == 1:
            found = (
                i for i, names in enumerate(self.names) if any(words[0] in f" {n}" for n in names)
            )
        else:
            found = (i for i, text in enumerate(self.text) if all(w in text for w in words))
        hits = (
            (i, *self._rank(q, words, self.names[i], self.extras[i]))
            for i in found
            if self.rows[i]["id"] not in exclude
        )
        return [
            (self.label(self.rows[i], kind, text), self.rows[i]["id"])
            for i, _, kind, text in nsmallest(limit, hits, key=lambda hit: (hit[1], hit[0]))
        ]

    def _rank(self, q, words, names, extras) -> tuple[int, str | None, str | None]:
        if q in names:
            return 0, None, None  # the exact name or acronym
        in_name = any(f" {q}" in f" {n}" for n in names)
        if any(n.startswith(f"{q} ") for n in names) or (
            in_name
            and any(
                k == "place" and norm.startswith(q) and any(f" {norm} " in f" {n} " for n in names)
                for k, _, norm in extras
            )
        ):
            return 1, None, None
        if any(f" {q} " in f" {n} " for n in names):
            return 2, None, None
        if any(n.startswith(q) for n in names):
            return 3, None, None
        if in_name:
            return 4, None, None
        if all(w in " " + " ".join(names) for w in words):
            return 5, None, None
        for rank, kind in enumerate(self.kinds, start=6):
            for k, text, norm in extras:
                if k == kind and f" {q}" in f" {norm}":
                    return rank, kind, text
        return 6 + len(self.kinds), None, None  # the words are spread over the fields


def topic_finder(rows: list[dict]) -> Finder:
    def label(row: dict, kind: str | None, text: str | None) -> str:
        base = f"{row['display_name']} · {row['field']}"
        if kind == "keyword":
            return f"{base} (keyword: {text})"
        return f"{base} (in its description)" if kind == "description" else base

    return Finder(
        rows,
        names=lambda r: [r["display_name"]],
        extras=lambda r: (
            [("keyword", k) for k in _split(r.get("keywords"))]
            + [
                ("subfield", r.get("subfield")),
                ("field", r.get("field")),
                ("description", r.get("description")),
            ]
        ),  # fmt: skip
        kinds=["keyword", "subfield", "field", "description"],
        label=label,
        min_chars=1,
    )


def institution_label(row: dict) -> str:
    acronym = _split(row.get("acronyms"))[:1]
    place = ", ".join(x for x in [row.get("city"), row.get("country_code")] if x)
    name = row["display_name"] + (f" ({acronym[0]})" if acronym else "")
    return f"{name} · {place}" if place else name


def institution_finder(rows: list[dict]) -> Finder:
    def label(row: dict, kind: str | None, text: str | None) -> str:
        return institution_label(row) + (f" (also: {text})" if kind == "alias" else "")

    return Finder(
        rows,
        names=lambda r: [r["display_name"], *_split(r.get("acronyms"))],
        extras=lambda r: (
            [("alias", a) for a in _split(r.get("alternatives"))] + [("place", r.get("city"))]
        ),
        kinds=["alias", "place"],
        label=label,
    )
