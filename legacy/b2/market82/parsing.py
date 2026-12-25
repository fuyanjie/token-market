"""Local arithmetic, receipt parsing and date comparison without hidden information."""

import ast
import math
import operator
import re
import string
from collections import defaultdict

SCALES = ("none", "percent", "thousand", "million", "billion")


def norm(text):
    t = str(text).casefold().translate(str.maketrans("", "", string.punctuation))
    return " ".join(re.sub(r"\b(?:a|the|an)\b", " ", t).split())


def plain(text):
    t = " ".join(str(text).casefold().strip(" *\n\t").split())
    return re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", t)


def answer(text):
    m = re.findall(r"(?im)^\s*\**(?:final(?: answer)?|answer)\**\s*:\s*(.+)$", text)
    return (m[-1] if m else text).strip(" *\r\n\t")


def number_string(t):
    t = str(t).replace("−", "-").replace("×", "*").replace("÷", "/").replace("$", "").strip()
    return re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", t)


def amount(text, formula=True):
    """Evaluate only decimal literals, signs, parentheses and the four operations."""
    t = number_string(text)
    if not formula and re.fullmatch(r"\(\s*[\d.]+\s*\)", t):
        t = "-" + t[1:-1]
    if not re.fullmatch(r"[\s0-9.+/*()%\-]+", t):
        return None
    t = re.sub(r"(\d+(?:\.\d*)?|\.\d+)\s*%", r"(\1/100)", t)
    if not formula and not re.fullmatch(
        r"[+-]?(?:(?:\d+(?:\.\d*)?|\.\d+)|\((?:\d+(?:\.\d*)?|\.\d+)/100\))", t
    ):
        return None
    ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
    }

    def visit(x):
        if isinstance(x, ast.Constant) and type(x.value) in (int, float):
            return float(x.value)
        if isinstance(x, ast.UnaryOp) and isinstance(x.op, (ast.USub, ast.UAdd)):
            return (-1 if isinstance(x.op, ast.USub) else 1) * visit(x.operand)
        if isinstance(x, ast.BinOp) and type(x.op) in ops:
            return ops[type(x.op)](visit(x.left), visit(x.right))
        raise ValueError("Outside the arithmetic grammar")

    try:
        v = visit(ast.parse(t, mode="eval").body)
        return v if math.isfinite(v) else None
    except (ValueError, ArithmeticError, SyntaxError):
        return None


def parse_scaled(text, formula=True):
    parts = answer(text).split("|")
    if len(parts) != 2:
        return None
    value, scale = (v.strip(" *`").casefold() for v in parts)
    if not value or scale not in SCALES:
        return None
    if scale == "percent" and value.endswith("%"):
        value = value[:-1]
    num = amount(value, formula)
    return (num, scale) if num is not None else None


def packet(text, allowed):
    parsed = defaultdict(list)
    extra = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = [part.strip(" *`\r\t") for part in line.split("|")]
        if len(fields) != 3:
            extra += 1
            continue
        k, val, scale = fields
        k = k.rstrip(".):")
        if not k.isdigit() or int(k) not in allowed:
            extra += 1
            continue
        parsed[int(k)].append((val, scale.casefold()))
    out = {}
    for k, rows in parsed.items():
        if len(rows) != 1:
            extra += len(rows) - 1
            continue
        val, scale = rows[0]
        if val and val.casefold() not in {"unknown", "n/a"} and scale in SCALES:
            out[k] = (val, scale)
    return out, extra


def mapping(text):
    pairs = defaultdict(list)
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    for line in lines:
        s = re.sub(r"^(?:[-*•]|\d+[.)])\s*", "", line)
        if ":" not in s:
            continue
        k, v = s.rsplit(": ", 1) if ": " in s else s.split(":", 1)
        if plain(k):
            pairs[plain(k)].append(plain(v))
    return pairs, len(lines)


def date(text):
    val = text.split("|")[-1]
    matches = re.findall(r"(?<!\d)((?:1[6789]|20)\d\d)(?:-(\d{1,2})(?:-(\d{1,2}))?)?(?!\d)", val)
    if len(matches) != 1:
        return ()
    y, m, d = matches[0]
    if m and not 1 <= int(m) <= 12 or d and not 1 <= int(d) <= 31:
        return ()
    return tuple(int(x) for x in (y, m, d) if x)


def compare(dates, direction):
    a, b = dates
    n = min(len(a), len(b))
    if not n or a[:n] == b[:n]:
        return None
    return int((a[:n] < b[:n]) != (direction == "earlier"))


def missing(text):
    return not text.strip() or plain(text) in {
        "unknown",
        "n/a",
        "none",
        "not found",
        "not available",
        "not provided",
    }
