"""Made-up author records in the exact shape of OpenAlex /authors results.

Three planted groups of 10 researchers share the seed topic T11147 and differ in their
other top topics. Six more people have just one work on the seed topic, so the
'at least 2 works' rule must drop them. I2 is a sub-unit of I1.
"""

import random

SEED = ("T11147", "Misinformation and Its Impacts", ("3312", "Sociology and Political Science"))
GROUPS = {
    "media": [
        ("T10557", "Social Media and Politics", ("3315", "Communication")),
        ("T12300", "News Media Framing and Political Communication", ("3315", "Communication")),
        ("T13625", "Journalism and Media Studies", ("3315", "Communication")),
    ],
    "psychology": [
        ("T10314", "Social and Intergroup Psychology", ("3207", "Social Psychology")),
        ("T12400", "Paranormal Experiences and Beliefs", ("3207", "Social Psychology")),
        ("T12500", "Vaccine Coverage and Hesitancy", ("2713", "Epidemiology")),
    ],
    "law": [
        ("T10883", "Ethics and Social Impacts of AI", ("1702", "Artificial Intelligence")),
        ("T12600", "Digitalization, Law, and Regulation", ("3308", "Law")),
        ("T12700", "Freedom of Expression and Defamation", ("3308", "Law")),
    ],
}
INSTITUTIONS = {
    "I1": ("University of Example", "NL", ["I1"]),
    "I2": ("Example Institute for Media", "NL", ["I2", "I1"]),
}


def url(x: str) -> str:
    return f"https://openalex.org/{x}"


def topic(t: tuple, count: int) -> dict:
    tid, name, (sid, sname) = t
    return {
        "id": url(tid),
        "display_name": name,
        "count": count,
        "subfield": {"id": url(f"subfields/{sid}"), "display_name": sname},
    }


def institution(iid: str) -> dict:
    name, country, lineage = INSTITUTIONS[iid]
    return {"id": url(iid), "display_name": name, "country_code": country,
            "type": "education", "lineage": [url(x) for x in lineage]}  # fmt: skip


def authors(seed: int = 7) -> list[dict]:
    rnd = random.Random(seed)
    out = []
    for gi, (group, topics) in enumerate(GROUPS.items()):
        for i in range(10):
            counts = sorted((rnd.randint(5, 60) for _ in topics), reverse=True)
            out.append(
                {
                    "id": url(f"A{100 + 20 * gi + i}"),
                    "display_name": f"{group.title()} Researcher {i + 1}",
                    "orcid": "",
                    "works_count": sum(counts) + rnd.randint(10, 80),
                    "cited_by_count": rnd.randint(100, 5000),
                    "summary_stats": {"h_index": rnd.randint(5, 40)},
                    "last_known_institutions": [institution(rnd.choice(["I1", "I2"]))],
                    "topics": [topic(SEED, rnd.randint(2, 40))]
                    + [topic(t, c) for t, c in zip(topics, counts, strict=True)],
                }
            )
    for i in range(6):  # one work on the seed topic: must not make the map
        out.append(
            {
                "id": url(f"A{900 + i}"),
                "display_name": f"One-off Author {i + 1}",
                "orcid": "",
                "works_count": 3,
                "cited_by_count": 10,
                "summary_stats": {"h_index": 1},
                "last_known_institutions": [institution("I1")],
                "topics": [topic(SEED, 1), topic(GROUPS["media"][0], 2)],
            }
        )
    return out


def institution_rows() -> list[dict]:
    """The shipped institution list (data/institutions.csv), cut down to a few."""
    rows = [
        ("I887064364", "University of Amsterdam", "UvA", "Universiteit van Amsterdam",
         "Amsterdam", "NL"),
        ("I40120149", "University of Oxford", "", "", "Oxford", "GB"),
        ("I1", "University of Example", "UoE", "Universität Beispiel", "Exampletown", "NL"),
        ("I2", "Example Institute for Media", "", "", "Exampletown", "NL"),
    ]  # fmt: skip
    return [
        {"id": i, "display_name": n, "acronyms": a, "alternatives": alt, "city": c,
         "country_code": cc, "works_count": 9000 - 1000 * k}
        for k, (i, n, a, alt, c, cc) in enumerate(rows)
    ]  # fmt: skip


def lists(name: str, folder=None) -> list[dict]:
    """Stand-in for epistemap.lists.load_list."""
    return {"topics": topic_rows, "institutions": institution_rows}[name]()


KEYWORDS = {
    "T11147": "fake news; fact-checking; conspiracy beliefs",
    "T10557": "political polarization; echo chambers",
    "T10070": "civil conflict; rebel groups",
    "T99001": "armed conflict; peace processes",
}
EXTRA_TOPICS = [  # on the list, but nobody in authors() has them
    ("T10070", "Political Conflict and Governance", ("3312", "Sociology and Political Science")),
    ("T99001", "Peacebuilding and International Security", ("3320", "Political Science")),
]


def topic_rows() -> list[dict]:
    """The shipped topic list (data/topics.csv), cut down to the topics used here."""
    fields = {
        "3312": "Social Sciences", "3315": "Social Sciences", "3207": "Psychology",
        "2713": "Medicine", "1702": "Computer Science", "3308": "Social Sciences",
        "3320": "Social Sciences",
    }  # fmt: skip
    rows = [SEED] + [t for ts in GROUPS.values() for t in ts] + EXTRA_TOPICS
    return [
        {
            "id": tid,
            "display_name": name,
            "field": fields[sid],
            "subfield": sname,
            "keywords": KEYWORDS.get(tid, ""),
            "description": f"This cluster of papers studies {name.lower()}.",
            "works_count": 1000 - i,
        }
        for i, (tid, name, (sid, sname)) in enumerate(rows)
    ]
