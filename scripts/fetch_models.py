#!/usr/bin/env python3
"""Download the public PTM 65 nm bulk CMOS model card (not a foundry PDK).

The card is not redistributed with this repository. It is fetched from a pinned
commit of a third-party mirror and verified by SHA-256. The original source is
the Predictive Technology Model project: https://mec.umn.edu/ptm
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = ("https://raw.githubusercontent.com/Arcadia-1/gmoverid-skill/"
       "30ab431485ed9045d9df8a12bda545e163b6b1d8/"
       "transistor-models/assets/models/bulk_cmos/ptm65.lib")
SHA256 = "80ad3c0ea55ff0eaf345fe382b89c78ff2770f7eff8dfac4082a801c78b59e86"
DEST = Path(__file__).resolve().parents[1] / "models" / "ptm65.lib"


def main() -> int:
    data = DEST.read_bytes() if DEST.exists() else urllib.request.urlopen(URL, timeout=60).read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256:
        print(f"Checksum mismatch: {digest}", file=sys.stderr)
        return 1
    DEST.write_bytes(data)
    print(f"Model card ready: {DEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
