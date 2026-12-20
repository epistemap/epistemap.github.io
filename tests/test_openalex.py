import pytest
import requests

from epistemap import openalex as oa


def test_author_filter():
    assert oa.author_filter(["T1", "T2"], "I9") == (
        "topics.id:T1|T2,last_known_institutions.lineage:I9"
    )
    assert oa.author_filter(["T1", "T2"], ("I9", "I10")) == (
        "topics.id:T1|T2,last_known_institutions.lineage:I9|I10"
    )
    assert oa.author_filter(["T1"], None) == "topics.id:T1"


def fake_api(count):
    calls = []

    def get(self, path, **params):
        calls.append(params.get("page"))
        start = (params["page"] - 1) * params["per_page"]
        n = max(0, min(params["per_page"], count - start))
        return {"meta": {"count": count}, "results": [{"id": f"A{start + i}"} for i in range(n)]}

    return get, calls


def test_up_to_200_people_is_one_call(monkeypatch):
    get, calls = fake_api(150)
    monkeypatch.setattr(oa.OpenAlex, "get", get)
    count, found = oa.OpenAlex().authors_at(["T1"], "I1")
    assert (count, len(found), calls) == (150, 150, [1])


def test_207_people_is_two_calls(monkeypatch):
    get, calls = fake_api(207)
    monkeypatch.setattr(oa.OpenAlex, "get", get)
    count, found = oa.OpenAlex().authors_at(["T1"], "I1")
    assert count == 207 and len({a["id"] for a in found}) == 207 and sorted(calls) == [1, 2]


def test_combined_institutions_share_one_paging_cap(monkeypatch):
    get, calls = fake_api(5000)

    def get_combined(self, path, **params):
        assert params["filter"] == "topics.id:T1,last_known_institutions.lineage:I1|I2"
        return get(self, path, **params)

    monkeypatch.setattr(oa.OpenAlex, "get", get_combined)
    count, found = oa.OpenAlex().authors_at(["T1"], ("I1", "I2"))
    assert count == 5000 and len(found) == oa.MAX_AUTHORS and len(calls) == 5


def test_worldwide_group_limit_is_independent_of_list_page_size(monkeypatch):
    def get(self, path, **params):
        assert path == "/works" and params["group_by"] == "authorships.author.id"
        assert params["per_page"] == 200
        return {"group_by": [{"key": f"https://openalex.org/A{i}"} for i in range(200)]}

    monkeypatch.setattr(oa, "PAGE", 100)
    monkeypatch.setattr(oa.OpenAlex, "get", get)
    monkeypatch.setattr(oa.OpenAlex, "authors_by_id", lambda self, ids: ids)
    assert len(oa.OpenAlex().authors_worldwide(["T1"])) == 200


def test_daily_budget_uses_the_reset_time_from_openalex(monkeypatch):
    response = requests.Response()
    response.status_code = 429
    response._content = b'{"reason":"daily_budget"}'
    response.headers["X-RateLimit-Reset"] = "900"
    monkeypatch.setattr(requests.Session, "get", lambda *args, **kwargs: response)

    with pytest.raises(oa.BudgetExhausted) as error:
        oa.OpenAlex().get("/authors")

    assert error.value.reset_seconds == 900


def test_records_by_id_come_100_per_call(monkeypatch):
    calls = []

    def get(self, path, **params):
        ids = params["filter"].removeprefix("openalex:").split("|")
        calls.append(len(ids))
        return {"results": [{"id": i} for i in ids]}

    monkeypatch.setattr(oa.OpenAlex, "get", get)
    found = oa.OpenAlex().authors_by_id([f"A{i}" for i in range(250)])
    assert len(found) == 250 and sorted(calls) == [50, 100, 100]


def test_lists_follow_the_cursor_to_the_end(monkeypatch):
    calls, seen = [], []

    def get(self, path, **params):
        calls.append(params["cursor"])
        page = 0 if params["cursor"] == "*" else int(params["cursor"])
        n = max(0, min(params["per_page"], 450 - page * params["per_page"]))
        rows = [
            {"id": f"https://openalex.org/I{page * 200 + i}", "display_name": "X",
             "display_name_acronyms": ["XU"], "display_name_alternatives": ["Ex; Why", "Zed"],
             "geo": {"city": "Leiden"}, "country_code": "NL", "works_count": 2000}
            for i in range(n)
        ]  # fmt: skip
        return {"meta": {"count": 450, "next_cursor": str(page + 1)}, "results": rows}

    monkeypatch.setattr(oa.OpenAlex, "get", get)
    rows = oa.OpenAlex().all_institutions(progress=lambda done, total: seen.append(done))
    assert len(rows) == 450 and calls == ["*", "1", "2", "3"]  # the empty 4th page ends it
    assert seen == [200, 400, 450]
    assert rows[0] == {
        "id": "I0", "display_name": "X", "acronyms": "XU", "alternatives": "Ex, Why; Zed",
        "city": "Leiden", "country_code": "NL", "works_count": 2000,
    }  # fmt: skip


def test_topics_keep_their_keywords_and_description(monkeypatch):
    topic = {
        "id": "https://openalex.org/T10070", "display_name": "Political Conflict and Governance",
        "description": "This cluster of papers ...",
        "keywords": [{"display_name": "civil conflict"}, {"display_name": "rebel groups"}],
        "subfield": {"display_name": "Sociology and Political Science"},
        "field": {"display_name": "Social Sciences"}, "works_count": 95177,
    }  # fmt: skip

    def get(self, path, **params):
        assert params["select"] == oa.TOPIC_FIELDS
        first = params["cursor"] == "*"
        return {"meta": {"next_cursor": "x"}, "results": [topic] if first else []}

    monkeypatch.setattr(oa.OpenAlex, "get", get)
    (row,) = oa.OpenAlex().all_topics()
    assert row["keywords"] == "civil conflict; rebel groups"
    assert (row["subfield"], row["field"]) == ("Sociology and Political Science", "Social Sciences")
