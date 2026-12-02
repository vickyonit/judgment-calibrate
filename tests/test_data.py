import pytest

from judgment_calibrate.data import Case, assign_splits, duplicate_text_conflicts, load_cases, parse_label
from judgment_calibrate.errors import UsageError


def write(tmp_path, text, name="c.csv"):
    p = tmp_path / name
    p.write_text(text)
    return p


def test_label_parsing():
    assert parse_label("Yes", "x") is True and parse_label("0", "x") is False and parse_label(True, "x") is True
    with pytest.raises(UsageError, match="label must be"):
        parse_label("maybe", "row 3")


def test_load_and_errors(tmp_path):
    ok = write(tmp_path, "id,text,label\na,hello,true\nb,world,0\n")
    cs = load_cases(ok)
    assert [c.label for c in cs] == [True, False]
    with pytest.raises(UsageError, match="duplicate id"):
        load_cases(write(tmp_path, "id,text,label\na,x,1\na,y,0\n", "d.csv"))
    with pytest.raises(UsageError, match="missing text"):
        load_cases(write(tmp_path, "id,text,label\na,,1\n", "e.csv"))
    with pytest.raises(UsageError, match="missing label"):
        load_cases(write(tmp_path, "id,text,label\na,x,\n", "f.csv"))
    with pytest.raises(UsageError, match="split must be"):
        load_cases(write(tmp_path, "id,text,label,split\na,x,1,holdout\n", "g.csv"))
    with pytest.raises(UsageError, match="not found"):
        load_cases(tmp_path / "nope.csv")


def test_jsonl(tmp_path):
    p = tmp_path / "c.jsonl"
    p.write_text('{"id":"a","text":"hi","label":true}\n{"id":"b","text":"yo","label":"no"}\n')
    assert [c.label for c in load_cases(p)] == [True, False]


def test_split_assignment_is_seeded_stratified_and_complete():
    cs = [Case(f"id{i:03d}", f"t{i}", i % 4 == 0) for i in range(200)]
    a, assigned = assign_splits(cs, 7)
    b, _ = assign_splits(cs, 7)
    assert assigned and a == b
    assert {c.split for c in a} == {"calibrate", "test"}
    pos_cal = sum(1 for c in a if c.split == "calibrate" and c.label)
    pos_all = sum(1 for c in a if c.label)
    assert abs(pos_cal - pos_all / 2) <= 1
    c, _ = assign_splits(cs, 8)
    assert a != c


def test_mixed_split_is_error():
    cs = [Case("a", "x", True, "calibrate"), Case("b", "y", False, None)]
    with pytest.raises(UsageError, match="every row or on none"):
        assign_splits(cs, 1)


def test_conflicting_duplicate_texts_counted():
    cs = [Case("a", "same", True), Case("b", "same", False), Case("c", "other", True)]
    assert duplicate_text_conflicts(cs) == 1
