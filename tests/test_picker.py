"""The rules for adding and removing picks. The browser's word is never taken for them."""

from epistemap.picker import updated

ALLOWED = {"T1", "T2", "T3"}


def change(chosen, **event):
    return updated(chosen, allowed=ALLOWED, limit=2, **event)


def test_nothing_happened_nothing_changes():
    chosen = ["T1"]
    assert change(chosen) == ["T1"]
    assert change(chosen) is not chosen  # the caller's list is never modified


def test_a_pick_is_added_at_the_end():
    assert change([], picked="T2") == ["T2"]
    assert change(["T2"], picked="T1") == ["T2", "T1"]


def test_the_same_pick_twice_counts_once():
    assert change(["T1"], picked="T1") == ["T1"]


def test_only_listed_ids_can_be_picked():
    assert change([], picked="T9") == []
    assert change([], picked="") == []
    for forged in (None, 7, ["T1"], {"id": "T1"}):
        assert change(["T2"], picked=forged) == ["T2"]


def test_the_limit_holds():
    assert change(["T1", "T2"], picked="T3") == ["T1", "T2"]


def test_a_removal_keeps_the_order_of_the_rest():
    assert updated(["T1", "T2", "T3"], removed="T2", allowed=ALLOWED, limit=3) == ["T1", "T3"]
    assert change(["T1"], removed="T9") == ["T1"]  # not chosen: nothing to do
    assert change(["T1"], removed=["T1"]) == ["T1"]


def test_a_pick_from_a_shared_link_can_be_removed_even_if_unlisted():
    assert change(["I555", "T1"], removed="I555") == ["T1"]


def test_removing_makes_room_for_a_pick_in_the_same_event():
    assert change(["T1", "T2"], removed="T1", picked="T3") == ["T2", "T3"]
