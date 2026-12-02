import json
import time

from conftest import FAKE_KEY, ok_response, p_from_text
from judgment_calibrate.cache import Cache
from judgment_calibrate.config import Config, Question
from judgment_calibrate.data import Case
from judgment_calibrate.providers.jev import JevProvider
from judgment_calibrate.runner import ledger_total, run_cases, write_scores

Q = Question(name="q", type="noul", instructions="Is it fraud?", criteria={"true": "fraud", "false": "not"})


def provider(url, **kw):
    kw.setdefault("sleep", lambda s: None)
    kw.setdefault("backoff", 0.01)
    return JevProvider("jev-1.14.0", url, FAKE_KEY, **kw)


def test_success_and_request_shape(mock_factory):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, 0.42), {}))
    a = provider(m.url).ask("hello", Q)
    assert a.error is None and a.p_yes == 0.42 and a.model_resolved == "jev-1.14.0"
    body, headers = m.requests[0]
    assert body == {"model": "jev-1.14.0", "state": "hello",
                    "questions": {"q": {"type": "noul", "instructions": "Is it fraud?",
                                        "criteria": {"true": "fraud", "false": "not"}}}}
    assert headers["Authorization"] == f"Bearer {FAKE_KEY}"
    assert a.answer == {"type": "noul", "noul": 0.42}


def test_request_id_header_is_captured(mock_factory):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, 0.3), {"x-typesafe-request-id": "req_abc"}))
    assert provider(m.url).ask("x", Q).request_id == "req_abc"


def test_429_then_success_honours_retry_after(mock_factory):
    sleeps = []
    m = mock_factory(lambda b, k, h: (429, {"detail": "slow"}, {"Retry-After": "2"}) if k == 1 else (200, ok_response(b, 0.1), {}))
    a = provider(m.url, sleep=sleeps.append).ask("x", Q)
    assert a.error is None and a.attempts == 2
    assert sleeps and 2.0 <= sleeps[0] < 2.1


def test_5xx_retried_then_error(mock_factory):
    m = mock_factory(lambda b, k, h: (503, {"detail": "echo of input: secret text"}, {}))
    a = provider(m.url, max_attempts=3).ask("secret text", Q)
    assert a.error == {"kind": "http", "status": 503} and a.attempts == 3 and m.calls == 3
    assert "secret" not in json.dumps(a.error)


def test_401_not_retried(mock_factory):
    m = mock_factory(lambda b, k, h: (401, {"detail": "bad key"}, {}))
    a = provider(m.url).ask("x", Q)
    assert a.error["kind"] == "auth" and m.calls == 1


def test_400_not_retried(mock_factory):
    m = mock_factory(lambda b, k, h: (400, {"detail": "no"}, {}))
    a = provider(m.url).ask("x", Q)
    assert a.error == {"kind": "http", "status": 400} and m.calls == 1


def test_bad_shapes_are_errors_not_numbers(mock_factory):
    bodies = [
        lambda b: {"model": "m", "answers": {"q": {"type": "noul", "noul": True}}},       # bool
        lambda b: {"model": "m", "answers": {"q": {"type": "noul", "noul": 1.5}}},        # out of range
        lambda b: {"model": "m", "answers": {"q": {"type": "noul", "noul": "0.5"}}},      # string
        lambda b: {"model": "m", "answers": {"q": {"type": "noul", "noul": float("nan")}}},
        lambda b: {"model": "m", "answers": {"q": {"type": "choice", "choice": "a"}}},    # wrong type
        lambda b: {"model": "m", "answers": {}},
        lambda b: {"model": "m"},
        lambda b: {"model": "m", "answers": {"q": {"type": "refusal"}}},
    ]
    for make in bodies:
        m = mock_factory(lambda b, k, h, make=make: (200, make(b), {}))
        a = provider(m.url).ask("x", Q)
        assert a.p_yes is None and a.error and a.error["kind"] == "bad_shape", make
        assert m.calls == 1


def test_non_json_body(mock_factory):
    m = mock_factory(lambda b, k, h: (200, b"<html>no</html>", {}))
    a = provider(m.url).ask("x", Q)
    assert a.error["kind"] == "bad_json"


def test_timeout_is_network_error(mock_factory):
    def slow(b, k, h):
        time.sleep(0.6)
        return 200, ok_response(b, 0.1), {}
    m = mock_factory(slow)
    a = provider(m.url, timeout=0.2, max_attempts=2).ask("x", Q)
    assert a.error == {"kind": "network", "status": None}


def cfg_for(url, **kw):
    return Config(question=Q, base_url=url, model="jev-1.14.0", concurrency=kw.pop("concurrency", 4),
                  max_spend_usd=kw.pop("max_spend_usd", 1.0), total_cap_usd=kw.pop("total_cap_usd", 1.0), **kw)


def cases(n, dup=False):
    out = []
    for i in range(n):
        text = f"fraud case {i}" if i % 2 == 0 else f"routine case {i}"
        out.append(Case(f"c{i:03d}", text, i % 2 == 0, "calibrate"))
    if dup:
        out.append(Case("dup", "fraud case 0", True, "calibrate"))
    return out


def test_runner_resume_makes_no_new_requests(mock_factory, tmp_path):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, p_from_text(b["state"])), {}))
    cfg = cfg_for(m.url)
    cs = cases(10)
    out = tmp_path / "out"; out.mkdir()
    r1 = run_cases(cs, cfg, provider(m.url), Cache(out / "responses.jsonl"), out)
    assert r1.ok == 10 and m.calls == 10
    r2 = run_cases(cs, cfg, provider(m.url), Cache(out / "responses.jsonl"), out)
    assert r2.ok == 0 and r2.cached == 10 and m.calls == 10
    p = write_scores(cs, {c.id for c in cs}, cfg, Cache(out / "responses.jsonl"), out)
    lines = p.read_text().splitlines()
    assert lines[0] == "id,split,label,p,status" and len(lines) == 11
    assert lines[1].startswith("c000,calibrate,true,0.9,ok")


def test_duplicate_texts_sent_once(mock_factory, tmp_path):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, 0.9), {}))
    cfg = cfg_for(m.url)
    cs = cases(4, dup=True)
    out = tmp_path / "o"; out.mkdir()
    r = run_cases(cs, cfg, provider(m.url), Cache(out / "r.jsonl"), out)
    assert m.calls == 4 and r.ok == 5
    write_scores(cs, {c.id for c in cs}, cfg, Cache(out / "r.jsonl"), out)
    assert "dup,calibrate,true,0.9,ok" in (out / "scores.csv").read_text()


def test_cache_does_not_store_case_text_or_key(mock_factory, tmp_path):
    m = mock_factory(lambda b, k, h: (200, ok_response(b, 0.9), {}))
    cfg = cfg_for(m.url)
    out = tmp_path / "o"; out.mkdir()
    run_cases([Case("a", "my secret transaction text", True, "calibrate")], cfg, provider(m.url), Cache(out / "r.jsonl"), out)
    blob = (out / "r.jsonl").read_text()
    assert "secret transaction" not in blob and FAKE_KEY not in blob


def test_spend_cap_no_overshoot_with_concurrency(mock_factory, tmp_path, ledger):
    def fn(b, k, h):
        r = ok_response(b, 0.1)
        r["usage"]["input_tokens"] = 380   # realistic: measured mean at G1 was 384
        return 200, r, {}
    m = mock_factory(fn)
    # about 380 tokens x $0.042/M = 1.6e-5 per request; a 5e-5 cap allows only a few
    cfg = cfg_for(m.url, concurrency=8, max_spend_usd=5e-5)
    cs = cases(40)
    out = tmp_path / "o"; out.mkdir()
    r = run_cases(cs, cfg, provider(m.url), Cache(out / "r.jsonl"), out)
    assert r.stop_reason == "cap"
    assert 0 < r.ok < 40
    assert r.spent_usd <= 5e-5
    assert m.calls == r.ok
    assert abs(ledger_total() - r.spent_usd) < 1e-9


def test_total_cap_uses_ledger(mock_factory, tmp_path, ledger):
    ledger.write_text(json.dumps({"usd": 0.99}) + "\n")
    m = mock_factory(lambda b, k, h: (200, ok_response(b, 0.1), {}))
    cfg = cfg_for(m.url, total_cap_usd=1.0)
    out = tmp_path / "o"; out.mkdir()
    r = run_cases(cases(5), cfg, provider(m.url), Cache(out / "r.jsonl"), out)
    assert r.stop_reason in (None, "total_cap")
    assert ledger_total() <= 1.0 + 1e-6


def test_failures_recorded_and_retried_next_run(mock_factory, tmp_path):
    state = {"fail": True}
    def fn(b, k, h):
        if state["fail"] and "case 1" in b["state"]:
            return 400, {"detail": "x"}, {}
        return 200, ok_response(b, 0.9), {}
    m = mock_factory(fn)
    cfg = cfg_for(m.url)
    cs = cases(4)
    out = tmp_path / "o"; out.mkdir()
    r = run_cases(cs, cfg, provider(m.url), Cache(out / "r.jsonl"), out)
    assert r.failed == 1 and r.ok == 3
    write_scores(cs, {c.id for c in cs}, cfg, Cache(out / "r.jsonl"), out)
    assert "c001,calibrate,false,,error:http" in (out / "scores.csv").read_text()
    state["fail"] = False
    r2 = run_cases(cs, cfg, provider(m.url), Cache(out / "r.jsonl"), out)
    assert r2.ok == 1 and r2.failed == 0
    write_scores(cs, {c.id for c in cs}, cfg, Cache(out / "r.jsonl"), out)
    assert "c001,calibrate,false,0.9,ok" in (out / "scores.csv").read_text()


def test_auth_failure_stops_run(mock_factory, tmp_path):
    m = mock_factory(lambda b, k, h: (401, {"detail": "no"}, {}))
    cfg = cfg_for(m.url, concurrency=2)
    out = tmp_path / "o"; out.mkdir()
    r = run_cases(cases(30), cfg, provider(m.url), Cache(out / "r.jsonl"), out)
    assert r.stop_reason == "auth" and m.calls < 30


def test_torn_cache_line_is_ignored(tmp_path):
    p = tmp_path / "r.jsonl"
    p.write_text(json.dumps({"key": "k1", "status": "ok", "p": 0.5}) + "\n" + '{"key": "k2", "sta')
    c = Cache(p)
    assert "k1" in c.success and "k2" not in c.success


def test_first_success_is_authoritative(tmp_path):
    p = tmp_path / "r.jsonl"
    c = Cache(p)
    c.append({"key": "k", "status": "error", "error": {"kind": "network"}})
    c.append({"key": "k", "status": "ok", "p": 0.1})
    c.append({"key": "k", "status": "ok", "p": 0.9})
    c2 = Cache(p)
    assert c2.success["k"]["p"] == 0.1
