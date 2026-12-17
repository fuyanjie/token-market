"""Keyed cell scoring for a fixed-schema table with a variable entity list."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re
import unicodedata


def key(s):
    s = unicodedata.normalize("NFKC", s).casefold().replace("−", "-")
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    s = re.sub(r"(\d+)\.0+\b", r"\1", s)
    return " ".join(re.findall(r"[+-]?\d+(?:\.\d+)?|[^\W\d_]+|[%€£$]", s))


@dataclass
class Table:
    cells: set = field(default_factory=set)
    errors: int = 0
    names: set = field(default_factory=set)

    def add(self, name, columns, values):
        n = key(name)
        if not n:
            self.errors += 1
            return
        self.names.add(n)
        for col, value in zip(columns, values, strict=True):
            val = key(value)
            if val and val not in ("unknown", "not provided", "not available", "n a"):
                self.cells.add((n, col, val))

    def __add__(self, other):
        return Table(self.cells | other.cells, self.errors + other.errors, self.names | other.names)

    def facts(self):
        return len(self.cells) + self.errors

    def signals(self):
        return dict(
            valid=not self.errors and bool(self.cells),
            entries=len(self.names),
            cells=len(self.cells),
            format_errors=self.errors,
        )


def parse(text, columns):
    table = Table()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.upper() == "NONE" or line.startswith("```"):
            continue
        if line.startswith("|") and line.endswith("|"):
            line = line[1:-1]
        if not line.strip("- |:"):
            continue
        parts = [s.strip(" *`") for s in line.split("|")]
        if len(parts) != len(columns) + 1:
            table.errors += 1
            continue
        if key(parts[0]) in ("entity", "name") and list(map(key, parts[1:])) == list(map(key, columns)):
            continue
        table.add(parts[0], columns, parts[1:])
    return table


def reference(rows, columns):
    truth = Table()
    for name, *values in rows:
        truth.add(name, columns, values)
    assert len(truth.names) == len(rows) and len(truth.cells) == len(rows) * len(columns)
    return truth


def grade(table, truth):
    hits = len(table.cells & truth.cells)
    denom = table.facts() + truth.facts()
    return dict(y=int(2 * hits == denom and table.names == truth.names), points=2 * hits / denom)


def token_credit(table, truth):
    options = defaultdict(list)
    for name, col, val in table.cells:
        options[name, col].append(Counter(val.split()))
    score = 0.0
    for name, col, val in sorted(truth.cells):
        target = Counter(val.split())
        score += max(
            (
                2 * sum((target & r).values()) / (sum(target.values()) + sum(r.values()))
                for r in options[name, col]
            ),
            default=0.0,
        )
    return 2 * score / (table.facts() + truth.facts())
