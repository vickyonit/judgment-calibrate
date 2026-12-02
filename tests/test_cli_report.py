import csv
import json
import random
from pathlib import Path

import pytest

from conftest import FAKE_KEY, ok_response, p_from_text
from judgment_calibrate import cli


def write_scores(path, n_cal=1500, n_test=1500, seed=1, test_status=None, cal_pos_limit=None):
    rng = random.Random(seed)
    rows = []
    for split, n in (("calibrate", n_cal), ("test", n_test)):
        for i in range(n):
            p = round(rng.random() ** 3, 4)
            y = 1 if rng.random() < p else 0
            rows.append((f"{split[:1]}{i:05d}", split, "true" if y else "false", repr(p), "ok"))
    if cal_pos_limit is not None:
        kept, pos = [], 0
        for r in rows:
            if r[1] == "calibrate" and r[2] == "true":
                if pos >= cal_pos_limit:
                    continue
                pos += 1
            kept.append(r)
        rows = kept
    if test_status:
        rows = [r if not (r[1] == "test" and idx % 50 == 0) else (r[0], r[1], r[2], "", test_status)
                for idx, r in enumerate(rows)]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "split", "label", "p", "status"])
        w.writerows(rows)
    return path


def run(argv):
    return cli._main(argv)


def test_report_end_to_end_and_deterministic(tmp_path, capsys):
    s = write_scores(tmp_path / "scores.csv")
    assert run(["report", "--scores", str(s), "--out", str(tmp_path / "r1"), "--boot", "100"]) == 0
    assert run(["report", "--scores", str(s), "--out", str(tmp_path / "r2"), "--boot", "100"]) == 0
    a = (tmp_path / "r1" / "report.json").read_bytes()
    assert a == (tmp_path / "r2" / "report.json").read_bytes()
    for f in ("report.md", "reliability_equal_width.svg", "reliability_equal_mass.svg", "cost_curve.svg"):
        assert (tmp_path / "r1" / f).stat().st_size > 200
    j = json.loads(a)
    assert "time" not in json.dumps(j).lower().replace("timing", "")
    assert j["costs"]["headline"] == "15:1"
    md = (tmp_path / "r1" / "report.md").read_text()
    assert "What this cannot tell you" in md and "descriptive, not a confidence interval" in md
    assert "—" not in md
    for svg in ("reliability_equal_width.svg", "cost_curve.svg"):
        t = (tmp_path / "r1" / svg).read_text()
        assert t.startswith("<svg") and "<title" in t and "<desc" in t


def test_insufficient_data_exit_3(tmp_path, capsys):
    s = write_scores(tmp_path / "s.csv", n_cal=400, n_test=200, cal_pos_limit=10)
    assert run(["report", "--scores", str(s), "--out", str(tmp_path / "r"), "--boot", "50"]) == 3
    assert "Not enough data" in capsys.readouterr().err


def test_zero_positives_message(tmp_path, capsys):
    rows = [("a%03d" % i, "calibrate", "false", "0.01", "ok") for i in range(100)]
    p = tmp_path / "s.csv"
    p.write_text("id,split,label,p,status\n" + "\n".join(",".join(r) for r in rows) + "\n")
    assert run(["report", "--scores", str(p), "--out", str(tmp_path / "r")]) == 3
    assert "no positive cases" in capsys.readouterr().err


def test_no_test_split_makes_no_cost_claim(tmp_path, capsys):
    s = write_scores(tmp_path / "s.csv", n_test=0)
    assert run(["report", "--scores", str(s), "--out", str(tmp_path / "r"), "--boot", "50"]) == 0
    md = (tmp_path / "r" / "report.md").read_text()
    assert "no cost claim" in md.lower()
    j = json.loads((tmp_path / "r" / "report.json").read_text())
    assert j["held_out"] is None and j["nested_contrast_headline"] is None


def test_failures_reported_both_ways(tmp_path):
    s = write_scores(tmp_path / "s.csv", test_status="error:http")
    assert run(["report", "--scores", str(s), "--out", str(tmp_path / "r"), "--boot", "50"]) == 0
    j = json.loads((tmp_path / "r" / "report.json").read_text())
    h = j["held_out"]["15:1"]["data_based"]
    assert j["failures"]["test"]["total"] > 0
    assert h["cost_per_1000_failed_as_negative"] >= h["cost_per_1000_failed_excluded"] * 0.9
    assert "failed" in (tmp_path / "r" / "report.md").read_text().lower()


def test_costs_override_and_validation(tmp_path):
    s = write_scores(tmp_path / "s.csv", n_cal=600, n_test=600)
    assert run(["report", "--scores", str(s), "--costs", "5:1", "--out", str(tmp_path / "r"), "--boot", "50"]) == 0
    assert json.loads((tmp_path / "r" / "report.json").read_text())["costs"]["headline"] == "5:1"
    assert run(["report", "--scores", str(s), "--costs", "abc", "--out", str(tmp_path / "x")]) == 2
    assert run(["report", "--scores", str(s), "--costs", "0:1", "--out", str(tmp_path / "x")]) == 2


def test_scores_validation(tmp_path):
    p = tmp_path / "s.csv"
    p.write_text("id,split,label,p,status\na,calibrate,true,1.5,ok\n")
    assert run(["report", "--scores", str(p), "--out", str(tmp_path / "r")]) == 2
    p.write_text("id,split,label,p,status\na,holdout,true,0.5,ok\n")
    assert run(["report", "--scores", str(p), "--out", str(tmp_path / "r")]) == 2
    assert run(["report", "--scores", str(tmp_path / "nope.csv"), "--out", str(tmp_path / "r")]) == 2


# ----------------------------------------------------------------- run / estimate

CFG = """
[question]
type = "noul"
name = "reports_fraud"
instructions = "Is the customer reporting fraud?"
[provider]
model = "jev-1.14.0"
base_url = "{url}"
[costs]
miss = 15
false_alarm = 1
[run]
concurrency = 4
"""


def make_cases(path, n=300):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "label"])
        for i in range(n):
            pos = i % 10 < 3
            w.writerow([f"id{i:04d}", f"fraud report number {i}" if pos else f"ordinary question {i}", "true" if pos else "false"])


def cfg_file(tmp_path, url):
    p = tmp_path / "c.toml"
    p.write_text(CFG.format(url=url))
    return p


def test_run_end_to_end_cli(tmp_path, mock_factory, capsys):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, p_from_text(b["state"])), {}))
    cfg = cfg_file(tmp_path, m.url)
    data = tmp_path / "cases.csv"
    make_cases(data)
    out = tmp_path / "out"
    # no --yes in a non-interactive shell: refuse
    assert run(["run", "--config", str(cfg), "--data", str(data), "--out", str(out)]) == 2
    assert m.calls == 0
    assert run(["run", "--config", str(cfg), "--data", str(data), "--out", str(out), "--yes"]) == 0
    assert m.calls == 300
    assert (out / "splits.csv").exists() and (out / "run.json").exists()
    meta = json.loads((out / "run.json").read_text())
    assert meta["models_returned"] == ["jev-1.14.0"] and meta["scored_ok"] == 300
    # second run: zero new requests
    assert run(["run", "--config", str(cfg), "--data", str(data), "--out", str(out)]) == 0
    assert m.calls == 300
    # the key must not appear in any output file or console output
    captured = capsys.readouterr()
    assert FAKE_KEY not in captured.out and FAKE_KEY not in captured.err
    for f in out.rglob("*"):
        if f.is_file():
            assert FAKE_KEY not in f.read_text(errors="ignore"), f
    # report on what we just produced
    assert run(["report", "--scores", str(out / "scores.csv"), "--out", str(out / "rep"), "--boot", "50"]) == 0
    md = (out / "rep" / "report.md").read_text()
    assert "cost-implied threshold" in md.lower()


def test_only_split_scores_only_that_split(tmp_path, mock_factory):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, p_from_text(b["state"])), {}))
    cfg = cfg_file(tmp_path, m.url)
    data = tmp_path / "cases.csv"
    with open(data, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "label", "split"])
        for i in range(20):
            w.writerow([f"id{i:02d}", f"fraud {i}", "true", "calibrate" if i < 12 else "test"])
    out = tmp_path / "out"
    assert run(["run", "--config", str(cfg), "--data", str(data), "--out", str(out), "--only-split", "calibrate", "--yes"]) == 0
    assert m.calls == 12
    rows = list(csv.DictReader(open(out / "scores.csv")))
    assert len(rows) == 12 and {r["split"] for r in rows} == {"calibrate"}
    assert run(["run", "--config", str(cfg), "--data", str(data), "--out", str(out), "--only-split", "test"]) == 0
    assert m.calls == 20
    assert len(list(csv.DictReader(open(out / "scores.csv")))) == 20


def test_estimate_makes_no_network_calls(tmp_path, mock_factory, capsys):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, 0.5), {}))
    cfg = cfg_file(tmp_path, m.url)
    data = tmp_path / "cases.csv"
    make_cases(data, 50)
    assert run(["estimate", "--config", str(cfg), "--data", str(data)]) == 0
    assert m.calls == 0
    assert "estimated cost" in capsys.readouterr().out


def test_missing_key_and_choice_config(tmp_path, monkeypatch, mock_factory, capsys):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, 0.5), {}))
    cfg = cfg_file(tmp_path, m.url)
    data = tmp_path / "cases.csv"
    make_cases(data, 20)
    monkeypatch.delenv("TYPESAFE_API_KEY")
    assert run(["run", "--config", str(cfg), "--data", str(data), "--out", str(tmp_path / "o"), "--yes"]) == 2
    assert "TYPESAFE_API_KEY" in capsys.readouterr().err
    bad = tmp_path / "choice.toml"
    bad.write_text('[question]\ntype = "choice"\nname = "x"\n')
    assert run(["estimate", "--config", str(bad), "--data", str(data)]) == 2
    assert "not supported yet" in capsys.readouterr().err


def test_failed_cases_give_exit_4(tmp_path, mock_factory):
    m = mock_factory(lambda b, k, h: (400, {"detail": "x"}, {}) if "question 7" in b["state"] else (200, ok_response(b, 0.5), {}))
    cfg = cfg_file(tmp_path, m.url)
    data = tmp_path / "cases.csv"
    make_cases(data, 30)
    out = tmp_path / "out"
    assert run(["run", "--config", str(cfg), "--data", str(data), "--out", str(out), "--yes"]) == 4
    assert "error:http" in (out / "scores.csv").read_text()


def test_show_worst_requires_data_and_prints_text(tmp_path):
    s = write_scores(tmp_path / "s.csv", n_cal=600, n_test=600)
    assert run(["report", "--scores", str(s), "--out", str(tmp_path / "r"), "--show-worst", "3"]) == 2
    data = tmp_path / "d.csv"
    with open(data, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "text", "label"])
        for r in csv.DictReader(open(s)):
            w.writerow([r["id"], f"text of {r['id']}", r["label"]])
    assert run(["report", "--scores", str(s), "--data", str(data), "--out", str(tmp_path / "r"), "--show-worst", "3", "--boot", "50"]) == 0
    assert "text of" in (tmp_path / "r" / "report.md").read_text()
