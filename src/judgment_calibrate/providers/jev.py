"""TypeSafe Jev provider (noul questions).

Request and response shapes are from TypeSafe's official docs (docs.typesafe.ai/api,
/primitives/noul.md), read 2026-12-02. The G1 smoke test re-checks them against a real response.
"""
from __future__ import annotations

import http.client
import json
import random
import time
import urllib.error
import urllib.request

from ..config import Question
from .base import Answer

PRICE_PER_INPUT_TOKEN = 0.042 / 1_000_000  # USD, official /models page, 2026-12-02
RETRY_STATUS = {429, 500, 502, 503, 504, 529}


class JevProvider:
    name = "jev"
    price_per_input_token = PRICE_PER_INPUT_TOKEN

    def __init__(self, model: str, base_url: str, api_key: str, timeout: float = 30.0,
                 max_attempts: int = 5, backoff: float = 1.0, sleep=time.sleep):
        self.model = model
        self.base_url = base_url
        self._api_key = api_key
        self.timeout = timeout
        self.max_attempts = max_attempts
        self.backoff = backoff
        self._sleep = sleep

    # ---- request

    def build_body(self, text: str, question: Question) -> dict:
        return {"model": self.model, "state": text, "questions": {question.name: question.wire()}}

    def _post_once(self, body: dict) -> tuple[int, dict | None, dict]:
        req = urllib.request.Request(
            self.base_url,
            data=json.dumps(body).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "Authorization": f"Bearer {self._api_key}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
                try:
                    return resp.status, json.loads(raw), dict(resp.headers)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    return resp.status, None, dict(resp.headers)
        except urllib.error.HTTPError as e:
            # The body is deliberately not read: error bodies can echo the input.
            return e.code, None, dict(e.headers or {})

    # ---- parsing

    @staticmethod
    def _valid_prob(x) -> bool:
        return type(x) in (int, float) and x == x and x not in (float("inf"), float("-inf")) and 0 <= x <= 1

    def _parse(self, data: dict, question: Question) -> Answer:
        keys = sorted(data) if isinstance(data, dict) else None
        answers = data.get("answers") if isinstance(data, dict) else None
        a = answers.get(question.name) if isinstance(answers, dict) else None
        if not isinstance(a, dict) or a.get("type") != "noul" or not self._valid_prob(a.get("noul")):
            return Answer(error={"kind": "bad_shape", "status": 200}, response_keys=keys)
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        it, ot = usage.get("input_tokens"), usage.get("output_tokens")
        return Answer(
            p_yes=float(a["noul"]),
            model_resolved=data.get("model") if isinstance(data.get("model"), str) else None,
            input_tokens=it if type(it) is int else None,
            output_tokens=ot if type(ot) is int else None,
            answer={"type": "noul", "noul": a["noul"]},
            response_keys=keys,
        )

    # ---- public

    def ask(self, text: str, question: Question) -> Answer:
        body = self.build_body(text, question)
        last: dict = {"kind": "unknown", "status": None}
        for attempt in range(1, self.max_attempts + 1):
            retry_after = None
            try:
                status, data, headers = self._post_once(body)
            except (urllib.error.URLError, TimeoutError, ConnectionError,
                    http.client.HTTPException, OSError):
                status, data, headers = None, None, {}
                last = {"kind": "network", "status": None}
            else:
                if status == 200:
                    if data is None:
                        return Answer(error={"kind": "bad_json", "status": 200}, attempts=attempt)
                    ans = self._parse(data, question)
                    ans.attempts = attempt
                    ans.request_id = {k.lower(): v for k, v in headers.items()}.get("x-typesafe-request-id")
                    return ans
                if status in (401, 403):
                    return Answer(error={"kind": "auth", "status": status}, attempts=attempt)
                last = {"kind": "http", "status": status}
                if status not in RETRY_STATUS:
                    return Answer(error=last, attempts=attempt)
                ra = {k.lower(): v for k, v in headers.items()}.get("retry-after")
                try:
                    retry_after = float(ra) if ra is not None else None
                except ValueError:
                    retry_after = None
            if attempt < self.max_attempts:
                delay = retry_after if retry_after is not None else self.backoff * (2 ** (attempt - 1))
                self._sleep(delay + random.random() * 0.1 * self.backoff)
        return Answer(error=last, attempts=self.max_attempts)
