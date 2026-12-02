"""Download BANKING77 from its canonical source and verify the checksums recorded in NOTICE."""
import hashlib
import sys
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/master/banking_data/"
SHA256 = {
    "train.csv": "b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b",
    "test.csv": "d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d",
}
DEST = Path(__file__).resolve().parent.parent / ".cache" / "banking77"


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    for name, want in SHA256.items():
        path = DEST / name
        if not path.exists():
            with urllib.request.urlopen(BASE + name, timeout=60) as r:
                path.write_bytes(r.read())
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != want:
            print(f"checksum mismatch for {name}: {got}", file=sys.stderr)
            return 1
        print(f"ok {name} {got}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
