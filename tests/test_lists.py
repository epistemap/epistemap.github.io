from epistemap import lists
from tests import synthetic as syn


def test_lists_round_trip(tmp_path):
    for name in ("topics", "institutions"):
        lists.save_list(name, syn.lists(name), tmp_path)
        assert lists.load_list(name, tmp_path) == syn.lists(name)


def test_missing_list_is_empty(tmp_path):
    assert lists.load_list("topics", tmp_path) == []
    assert lists.load_info(tmp_path) == {}


def ids(found):
    return [i for _, i in found]


def test_topic_search_matches_names_first_then_keywords_and_descriptions():
    find = lists.topic_finder(syn.topic_rows()).find
    found = find("conflict")
    # the name match first, then a topic that only has 'conflict' among its keywords
    assert ids(found) == ["T10070", "T99001"]
    assert found[1][0] == (
        "Peacebuilding and International Security · Social Sciences (keyword: armed conflict)"
    )
    assert ids(find("misinfo")) == ["T11147"]  # the start of a word is enough
    assert "(in its description)" in find("studies vaccine")[0][0]
    assert ids(find("m"))[0] == "T11147"  # topic names are searchable from the first letter
    assert find("conflict", exclude=frozenset({"T10070"}))[0][1] == "T99001"


def test_institution_search_knows_acronyms_other_names_and_accents():
    find = lists.institution_finder(syn.institution_rows()).find
    assert find("uva")[0] == ("University of Amsterdam (UvA) · Amsterdam, NL", "I887064364")
    assert ids(find("universiteit van")) == ["I887064364"]
    assert "(also: Universiteit van Amsterdam)" in find("universiteit van")[0][0]
    assert ids(find("UNIVERSITAT beispiel!")) == ["I1"]  # case, accents, punctuation
    assert ids(find("exampletown")) == ["I1", "I2"]  # by city, most works first
    assert ids(find("example")) == ["I2", "I1"]  # a name starting with it comes first


def test_institution_search_ranks_name_and_city_matches_together():
    amsterdam = syn.institution_rows()[0]
    centres = [
        {
            "id": f"I{i}",
            "display_name": f"Amsterdam Research Centre {i}",
            "city": "Amsterdam",
            "country_code": "NL",
            "works_count": 100,
        }
        for i in range(10, 25)
    ]
    find = lists.institution_finder([amsterdam, *centres]).find
    for query in ("amster", "Amsterdam", "uva"):
        assert ids(find(query))[0] == "I887064364"


def test_topic_search_ranks_all_matches_before_taking_the_limit():
    topic = syn.topic_rows()[0]
    rows = [
        {**topic, "id": f"T{i}", "display_name": f"Studies {i}", "keywords": "misinformation"}
        for i in range(1, 2002)
    ]
    assert ids(lists.topic_finder([*rows, topic]).find("misinfo", limit=1)) == [topic["id"]]


def test_refresh_checks_catch_a_broken_download():
    old = syn.institution_rows()
    new = [dict(r) for r in old[:2]]
    new[0]["display_name"] = "Universiteit van Amsterdam"
    change = lists.compare(old, new)
    assert change["removed"] == ["I1", "I2"] and change["added"] == []
    assert change["renamed"] == [
        ("I887064364", "University of Amsterdam", "Universiteit van Amsterdam")
    ]
    assert "renamed I887064364" in lists.describe("institutions", change)
    assert lists.problems("institutions", old, new) == [
        "institutions: 2 rows, down from 4 (an incomplete download?)"
    ]
    assert lists.problems("institutions", old, old + old[:1]) == ["institutions: 1 duplicate ids"]
    assert lists.problems("institutions", [], old[2:]) == [
        "institutions: missing I887064364, I40120149"
    ]
    assert lists.problems("topics", [], syn.topic_rows()) == []
