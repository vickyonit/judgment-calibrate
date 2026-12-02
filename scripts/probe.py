"""One live call to check the documented response shape (PLAN.md section 3, items U1, U5, U6).

Prints only structure: key names, value types, header names, whether the case text is echoed.
It never prints the API key, the case text or the full body.
"""
import json
import os
import sys
import time
import tomllib
import urllib.request
from pathlib import Path

cfg = tomllib.load(open(sys.argv[1], "rb"))
row = next(__import__("csv").DictReader(open(sys.argv[2], newline="", encoding="utf-8")))
key = os.environ[cfg["provider"]["api_key_env"]]
q = cfg["question"]
body = {"model": cfg["provider"]["model"], "state": row["text"],
        "questions": {q["name"]: {"type": "noul", "instructions": q["instructions"], "criteria": q["criteria"]}}}
req = urllib.request.Request(cfg["provider"]["base_url"], data=json.dumps(body).encode(), method="POST",
                             headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
t0 = time.time()
with urllib.request.urlopen(req, timeout=30) as r:
    raw = r.read()
    headers = dict(r.headers)
    status = r.status
dt = time.time() - t0
data = json.loads(raw)


def shape(o):
    if isinstance(o, dict):
        return {k: shape(v) for k, v in o.items()}
    return type(o).__name__


print("status", status, "seconds", round(dt, 3))
print("top-level keys:", sorted(data))
print("shape:", json.dumps(shape(data)))
ans = data["answers"][q["name"]]
print("answer keys:", sorted(ans), "| noul value type:", type(ans.get("noul")).__name__, "| in [0,1]:", 0 <= ans.get("noul", -1) <= 1)
print("model returned:", data.get("model"), "| usage:", data.get("usage"))
print("case text echoed in response body:", row["text"] in raw.decode("utf-8", "replace"))
interesting = {k: v for k, v in headers.items() if any(s in k.lower() for s in ("rate", "retry", "limit", "request-id", "x-request"))}
print("header names:", sorted(headers))
print("rate/request headers:", interesting)
