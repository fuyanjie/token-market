"""Generate and verify an operator-only opening list. No task or submission is read here."""

import argparse, hashlib, json, os, secrets, stat
from pathlib import Path

FORM = "market82/openings/1"


def check(n, blocks):
    if type(n) is not int or n < 1 or len(blocks) != n:
        raise ValueError("Invalid opening count")
    if not all(type(b) is int and 2**127 <= b < 2**128 for b in blocks) or len(set(blocks)) != n:
        raise ValueError("Use distinct 128-bit positive opening keys")
    if len({v % (2**64) for v in blocks}) != n:
        raise ValueError("Repeated opening stream")


def create(filename, n):
    if n < 1:
        raise ValueError("Positive number of openings required")
    blocks = [(1 << 127) + secrets.randbits(127) for _ in range(n)]
    check(n, blocks)
    body = (json.dumps(dict(format=FORM, openings=blocks), separators=(",", ":")) + "\n").encode()
    fd = os.open(filename, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(body)
    return hashlib.sha256(body).hexdigest()


def load(path, blocks=None, commitment=None):
    f = Path(path)
    info = f.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Require an owner-only regular file")
    body = f.read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    if commitment is not None and commitment != digest:
        raise ValueError("Opening commitment mismatch")
    data = json.loads(body)
    if (
        set(data) != {"format", "openings"}
        or data["format"] != FORM
        or type(data["openings"]) is not list
    ):
        raise ValueError("Schedule must be generated with judge.schedule")
    values = data["openings"]
    check(len(values) if blocks is None else blocks, values)
    return tuple(values), digest


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    p.add_argument("--blocks", type=int, required=True)
    a = p.parse_args()
    print(create(a.path, a.blocks))
