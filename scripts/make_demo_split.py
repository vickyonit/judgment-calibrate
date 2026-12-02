"""Build the demo splits from BANKING77 using labels only (no model calls).

Grouping, sizes and seed are fixed in demo/grouping.md and PLAN.md section 6.
Outputs (all under demo/):
  data/cases.csv    id,text,label,split   calibration (m per intent) + all official test rows
  data/dev.csv      id,text,label,split   100 rows (50 pos, 50 neg) for confirming the API shape and wording
  data/example.csv  id,text,label,split   small sample for examples/ (train rows not used elsewhere)
  splits.csv        id,intent,label,role  every train/test row and its role
  splits.sha256     sha256 of each output file
"""
import csv
import hashlib
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / ".cache" / "banking77"
OUT = ROOT / "demo"
SEED = 20261202
M = 30
POSITIVE = {"card_payment_not_recognised", "cash_withdrawal_not_recognised",
            "direct_debit_payment_not_recognised", "compromised_card"}
DEV_POS, DEV_NEG = 50, 50
EX_POS, EX_NEG = 80, 1520


def read(name):
    with open(SRC / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    train, test = read("train.csv"), read("test.csv")
    intents = {r["category"] for r in train}
    assert len(intents) == 77 and POSITIVE <= intents
    by_intent = defaultdict(list)
    for i, r in enumerate(train):
        by_intent[r["category"]].append(i)
    assert min(len(v) for v in by_intent.values()) >= M

    role = {}
    for intent, idxs in sorted(by_intent.items()):
        order = sorted(idxs)
        random.Random(f"{SEED}:calibration:{intent}").shuffle(order)
        for i in order[:M]:
            role[i] = "calibrate"

    rest = [i for i in range(len(train)) if i not in role]
    pos_rest = sorted(i for i in rest if train[i]["category"] in POSITIVE)
    neg_rest = sorted(i for i in rest if train[i]["category"] not in POSITIVE)
    rng = random.Random(f"{SEED}:dev")
    dev = rng.sample(pos_rest, DEV_POS) + rng.sample(neg_rest, DEV_NEG)
    for i in dev:
        role[i] = "dev"
    pos_rest = [i for i in pos_rest if i not in role]
    neg_rest = [i for i in neg_rest if i not in role]
    rng = random.Random(f"{SEED}:example")
    ex_pos = rng.sample(pos_rest, min(EX_POS, len(pos_rest)))
    ex_neg = rng.sample(neg_rest, EX_NEG)
    for i in ex_pos + ex_neg:
        role[i] = "example"

    def label(intent):
        return "true" if intent in POSITIVE else "false"

    cases = []
    for i, r in enumerate(train):
        if role.get(i) == "calibrate":
            cases.append((f"train-{i:05d}", r["text"], label(r["category"]), "calibrate"))
    for i, r in enumerate(test):
        cases.append((f"test-{i:04d}", r["text"], label(r["category"]), "test"))
    write(OUT / "data" / "cases.csv", ["id", "text", "label", "split"], cases)

    write(OUT / "data" / "dev.csv", ["id", "text", "label", "split"],
          [(f"train-{i:05d}", train[i]["text"], label(train[i]["category"]), "calibrate") for i in sorted(dev)])

    ex = sorted(ex_pos + ex_neg)
    # example file: label-stratified halves, deterministic
    rng = random.Random(f"{SEED}:example-split")
    half = {}
    for want in ("true", "false"):
        g = [i for i in ex if label(train[i]["category"]) == want]
        rng.shuffle(g)
        for j, i in enumerate(g):
            half[i] = "calibrate" if j < (len(g) + 1) // 2 else "test"
    write(OUT / "data" / "example.csv", ["id", "text", "label", "split"],
          [(f"train-{i:05d}", train[i]["text"], label(train[i]["category"]), half[i]) for i in ex])

    rows = [(f"train-{i:05d}", r["category"], label(r["category"]), role.get(i, "unused")) for i, r in enumerate(train)]
    rows += [(f"test-{i:04d}", r["category"], label(r["category"]), "test") for i, r in enumerate(test)]
    write(OUT / "splits.csv", ["id", "intent", "label", "role"], rows)

    sums = []
    for p in sorted([OUT / "splits.csv", *(OUT / "data").glob("*.csv")]):
        sums.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT)}")
    (OUT / "splits.sha256").write_text("\n".join(sums) + "\n")

    cal_pos = sum(1 for c in cases if c[3] == "calibrate" and c[2] == "true")
    te_pos = sum(1 for c in cases if c[3] == "test" and c[2] == "true")
    n_cal = sum(1 for c in cases if c[3] == "calibrate")
    n_te = sum(1 for c in cases if c[3] == "test")
    print(f"calibrate {n_cal} rows, {cal_pos} positive ({cal_pos / n_cal:.2%})")
    print(f"test      {n_te} rows, {te_pos} positive ({te_pos / n_te:.2%})")
    print(f"dev       {len(dev)} rows; example {len(ex)} rows ({len(ex_pos)} positive)")
    print("\n".join(sums))


if __name__ == "__main__":
    sys.exit(main())
