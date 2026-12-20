"""Thin OpenAlex client for epistemap. Every call here reads author or topic records.

OpenAlex API calls are billed against a daily budget ($1/day free per key).
Cursor paging past the first page requires a key. Prices this app relies on: autocomplete and
single records are free; list and group_by calls cost $0.0001. The app never uses
search calls ($0.001): topics and institutions are picked from lists shipped in data/,
which notebooks/update_lists.ipynb downloads now and then.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import requests

API = "https://api.openalex.org"
AUTHOR_FIELDS = "id,display_name,works_count,last_known_institutions,topics"
TOPIC_FIELDS = "id,display_name,description,keywords,subfield,field,works_count"
INSTITUTION_FIELDS = (
    "id,display_name,display_name_acronyms,display_name_alternatives,geo,country_code,works_count"
)
PAGE = 200  # list paging supports 100, with 200 still accepted
MAX_GROUPS = 200  # use one count-ordered page for the worldwide candidate pool
OR_MAX = 100  # most OR'd values in one filter
MAX_TOPICS = 10  # more OR'd topics.id values slow the key down to 1 request/second
MAX_INSTITUTIONS = OR_MAX
MAX_AUTHORS = 1000  # an institution map reads at most this many author records (5 calls)


class BudgetExhausted(RuntimeError):
    """The API key's daily budget is spent."""

    def __init__(self, reset_seconds: int | None):
        super().__init__("The OpenAlex daily budget is spent.")
        self.reset_seconds = reset_seconds


class OpenAlexUnavailable(RuntimeError):
    """OpenAlex could not complete a request."""


def short_id(value: str | None) -> str | None:
    """'https://openalex.org/A123' -> 'A123'."""
    return value.rsplit("/", 1)[-1] if value else None


def author_filter(topic_ids: list[str], institution_id: Sequence[str] | None) -> str:
    """Authors matching any selected topic and, when specified, any selected institution."""
    parts = ["topics.id:" + "|".join(topic_ids)]
    if institution_id:  # lineage: the institution and its sub-units
        ids = (institution_id,) if isinstance(institution_id, str) else institution_id
        parts.append("last_known_institutions.lineage:" + "|".join(ids))
    return ",".join(parts)


@dataclass
class OpenAlex:
    api_key: str | None = field(default=None, repr=False)
    timeout: float = 20.0
    spent_usd: float = 0.0
    session: requests.Session = field(default_factory=requests.Session, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def __post_init__(self) -> None:
        self.session.headers["User-Agent"] = "epistemap (+https://epistemap.github.io)"
        if self.api_key:  # a header, so the key never lands in URLs or logs
            self.session.headers["Authorization"] = f"Bearer {self.api_key}"

    def get(self, path: str, **params: Any) -> dict:
        for attempt in range(5):
            r = self.session.get(f"{API}{path}", params=params, timeout=self.timeout)
            if r.status_code == 200:
                data = r.json()
                with self._lock:
                    self.spent_usd += float((data.get("meta") or {}).get("cost_usd") or 0)
                return data
            if r.status_code == 429 and "daily_budget" in r.text:
                reset = r.headers.get("X-RateLimit-Reset", "")
                raise BudgetExhausted(int(reset) if reset.isdecimal() else None)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(min(float(r.headers.get("Retry-After", 2**attempt)), 30))
                continue
            r.raise_for_status()  # other 4xx: the request is wrong, don't retry
        raise OpenAlexUnavailable(f"OpenAlex kept failing for {path}")

    # Free calls -----------------------------------------------------------
    def entity(self, entity_id: str) -> dict:
        """One topic (T...) or institution (I...), e.g. to label a shared link. No cost."""
        kind = {"T": "topics", "I": "institutions"}[entity_id[0].upper()]
        return self.get(f"/{kind}/{entity_id}", select="id,display_name,works_count")

    # The lists shipped with the app (notebooks/update_lists.ipynb) ------------
    def _every(
        self, path: str, progress: Callable[[int, int], None] | None = None, **params: Any
    ) -> list[dict]:
        """All results of a list query, 200 per call, following the cursor (needs a key).

        progress(rows so far, total) is called after each call, e.g. to print progress.
        """
        rows, cursor = [], "*"
        while cursor:
            data = self.get(path, per_page=PAGE, cursor=cursor, **params)
            rows += data["results"]
            if progress and data["results"]:
                progress(len(rows), data["meta"].get("count") or len(rows))
            cursor = data["meta"].get("next_cursor") if data["results"] else None
        return rows

    def all_topics(self, progress: Callable[[int, int], None] | None = None) -> list[dict]:
        """Every OpenAlex topic with the words the search box matches. About 25 calls."""
        rows = self._every("/topics", progress, select=TOPIC_FIELDS, sort="works_count:desc")
        return [
            {
                "id": short_id(t["id"]),
                "display_name": t["display_name"],
                "field": _name(t.get("field")),
                "subfield": _name(t.get("subfield")),
                "keywords": _joined(t.get("keywords")),
                "description": t.get("description") or "",
                "works_count": t.get("works_count") or 0,
            }
            for t in rows
        ]

    def all_institutions(
        self, progress: Callable[[int, int], None] | None = None, min_works: int = 1
    ) -> list[dict]:
        """Every institution with at least min_works works, most first. About 700 calls."""
        rows = self._every(
            "/institutions",
            progress,
            filter=f"works_count:>{min_works - 1}",
            select=INSTITUTION_FIELDS,
            sort="works_count:desc",
        )
        return [
            {
                "id": short_id(i["id"]),
                "display_name": i["display_name"],
                "acronyms": _joined(i.get("display_name_acronyms")),
                "alternatives": _joined(i.get("display_name_alternatives")),
                "city": (i.get("geo") or {}).get("city") or "",
                "country_code": i.get("country_code") or "",
                "works_count": i.get("works_count") or 0,
            }
            for i in rows
        ]

    # The researchers ----------------------------------------------------------
    def authors_at(
        self, topic_ids: list[str], institution_id: Sequence[str], max_authors: int = MAX_AUTHORS
    ) -> tuple[int, list[dict]]:
        """(count, author records) across selected institutions: one call per 200 people."""
        flt = author_filter(topic_ids, institution_id)

        def page(n: int) -> dict:
            return self.get(
                "/authors", filter=flt, select=AUTHOR_FIELDS, per_page=PAGE, page=n,
                sort="works_count:desc",
            )  # fmt: skip

        first = page(1)
        count = first["meta"]["count"]
        pages = range(2, math.ceil(min(count, max_authors) / PAGE) + 1)
        with ThreadPoolExecutor(max_workers=4) as pool:
            rest = [a for p in pool.map(page, pages) for a in p["results"]]
        return count, (first["results"] + rest)[:max_authors]

    def authors_worldwide(self, topic_ids: list[str], n: int = MAX_GROUPS) -> list[dict]:
        """No institution: the n authors with most works on the topics, as author records.

        One group_by call over works picks them, then 1-2 calls fetch their records.
        """
        data = self.get(
            "/works",
            filter="topics.id:" + "|".join(topic_ids),
            group_by="authorships.author.id",
            per_page=min(n, MAX_GROUPS),
        )
        ids = [short_id(g["key"]) for g in data["group_by"] if g.get("key")]
        return self.authors_by_id([i for i in ids if i and i.startswith("A")])

    def authors_by_id(self, ids: list[str]) -> list[dict]:
        """Author records, 100 per call, fetched in parallel."""
        chunks = [ids[i : i + OR_MAX] for i in range(0, len(ids), OR_MAX)]

        def fetch(chunk: list[str]) -> list[dict]:
            return self.get(
                "/authors", filter="openalex:" + "|".join(chunk), per_page=OR_MAX,
                select=AUTHOR_FIELDS,
            )["results"]  # fmt: skip

        with ThreadPoolExecutor(max_workers=4) as pool:
            return [a for page in pool.map(fetch, chunks) for a in page]


def _name(entity: dict | None) -> str:
    return (entity or {}).get("display_name") or ""


def _joined(values: list | None) -> str:
    """['a', 'b'] or [{'display_name': 'a'}, ...] -> 'a; b' (one CSV cell)."""
    names = [v if isinstance(v, str) else _name(v) for v in values or []]
    return "; ".join(n.replace(";", ",").strip() for n in names if n and n.strip())
