"""Append-only response cache.

The key is a sha256 fingerprint of the request. Case text is NOT stored, but a
short or public text can be guessed from its fingerprint, so treat the cache as
sensitive. The first success row for a key is authoritative; error rows are
ignored once a success exists.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

REQUEST_SCHEMA_VERSION = 1


def request_key(provider: str, base_url: str, model: str, text: str, question_wire: dict, question_name: str) -> str:
    payload = {"v": REQUEST_SCHEMA_VERSION, "provider": provider, "base_url": base_url, "model": model,
               "text": text, "question": {"name": question_name, **question_wire}}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


class Cache:
    def __init__(self, path: Path):
        self.path = path
        self.success: dict[str, dict] = {}
        self.errors: dict[str, dict] = {}
        if path.exists():
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        row = json.loads(line)
                    except json.JSONDecodeError:
                        continue  # a torn last line from an interrupted run
                    k = row.get("key")
                    if not k:
                        continue
                    if row.get("status") == "ok":
                        self.success.setdefault(k, row)
                    else:
                        self.errors[k] = row

    def append(self, row: dict) -> None:
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
        if row.get("status") == "ok":
            self.success.setdefault(row["key"], row)
        else:
            self.errors[row["key"]] = row
