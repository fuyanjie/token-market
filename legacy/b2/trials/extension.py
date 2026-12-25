"""Additional natural aggregation tasks. Only task text and purchased reports enter prompts."""

import re


from trials.orders import Request

from trials.sql_scope import clean


from market82.catalog import ALL, FINAL

SCHEMA = "goals, shots, fouls, yellow cards, red cards, corner kicks, free kicks, offsides"

LIVE = (
    "Count match events for each side in this commentary. Use this order: "
    + SCHEMA
    + ". Goals, saved, missed and blocked attempts count as shots. Handball and dangerous play count as fouls. "
    "Count a card, not another foul, when a card refers to a preceding foul. "
    "Do not count score recaps as new goals. Include zeros. "
    "Use exactly two lines, A | eight comma-separated nonnegative integers for Away Team, "
    "then H | eight comma-separated nonnegative integers for Home Team. No explanation."
)

SQL = (
    "Find every matching row in the given table. For each, give the row number, a vertical bar, then the exact answer from that row. "
    "One line per result, like 13 | London. Give NONE if there are no results. Do not return the header or explanations."
)

EXPR = (
    "Write a query selecting a single column with one or more exact equality conditions joined by AND. "
    "Use column numbers, not names. First line: SELECT followed by a space and the column number. "
    "For every condition add a line: column number | value. Copy values from the table. No commentary or SQL punctuation. "
    "Example for returning column 3 where column 1 is Rome and column 4 is 1990:\nSELECT 3\n1 | Rome\n4 | 1990"
)


def fragments(s):
    return re.split(r"(?<=[.?!])\s+", s.strip())


def divide(text):
    seq = fragments(text)
    n = len(seq)
    possible = [
        j for j, t in enumerate(seq) if n * 0.26 < j < n * 0.74 and re.search(r"second half", t, re.I)
    ]
    j = min(possible, key=lambda z: abs(z - n / 2)) if possible else n // 2
    return (" ".join(seq[:j]), " ".join(seq[j:])), int(bool(possible))


def rules(text):
    """Transparent keyword counter, applied to the whole commentary."""
    nums = [[0] * 8 for _ in range(2)]
    for line in fragments(text.lower()):
        tags = [int(s == "home team") for s in re.findall(r"(?:away|home) team", line)]
        if not tags:
            continue
        a = nums[tags[0]]
        card = "card" in line
        goal = bool(re.search(r"\bscores?\b|\bscored\b|\bnet(?:s|ted)\b", line)) and not re.search(
            "first half|second half|full time|score (?:is|of|at)|end of|final score|level score", line
        )
        foul = bool(
            re.search("commits? (a |the )?foul|foul (?:by|committed)|dangerous play|handball", line)
        )
        if goal:
            a[0] += 1
        if goal or re.search(
            r"\bshot\b|attempt (?:is|from|miss)|hits (?:the )?(?:post|bar)|header|misses|blocked|is saved",
            line,
        ):
            a[1] += 1
        if foul and not card:
            a[2] += 1
        if "yellow card" in line:
            a[3] += 1
        if "red card" in line:
            a[4] += 1
        if (
            "corner" in line
            and re.search("corner kick|wins (?:a |the )?corner|corner (?:for|to|awarded)", line)
            and "following" not in line
        ):
            a[5] += 1
        if "free kick" in line and not re.search(
            "from (?:the |a )?(?:direct )?free kick|shot|header|blocked", line
        ):
            nums[tags[-1] if foul and len(tags) > 1 else tags[0]][6] += 1
        if "offside" in line:
            a[7] += 1
    return nums[0] + nums[1]


def render_counts(v):
    return "\n".join(
        label + " | " + ",".join(map(str, row)) for label, row in zip(("A", "H"), (v[:8], v[8:]))
    )


def score_pair(text):
    covered = {}
    extra = 0
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        key, sep, body = line.strip(" *\t").partition("|")
        tag = key.strip().casefold()
        if tag not in ("a", "h") or not sep or tag in covered:
            extra += 1
            continue
        cells = body.split(",")
        extra += max(0, len(cells) - 8)
        covered[tag] = [int(c) if c.strip().isdigit() else None for c in cells[:8]] + [None] * max(
            0, 8 - len(cells)
        )
    return [x for tag in ("a", "h") for x in covered.get(tag, [None] * 8)], extra


def table_text(x, start, end):
    head = " | ".join(f"{i}. {v}" for i, v in enumerate(x["cols"], 1))
    return (
        "Column numbers and names: "
        + head
        + "\n"
        + "\n".join(str(i + 1) + ": " + " | ".join(map(str, x["rows"][i])) for i in range(start, end))
    )


def parse_sql(x, text):
    lines = [s.strip() for s in text.strip().splitlines() if s.strip()]
    m = re.fullmatch(r"SELECT\s+(\d+)", lines[0] if lines else "", re.I)
    width = len(x["cols"])
    if not m or len(lines) < 2 or not 1 <= int(m[1]) <= width:
        return [], 1
    filters = []
    for line in lines[1:]:
        key, sep, value = line.partition("|")
        if not sep or not key.strip().isdigit() or not 1 <= int(key) <= width:
            return [], 1
        filters.append((int(key) - 1, clean(value)))
    sel = int(m[1]) - 1
    return [
        (i + 1, clean(r[sel]))
        for i, r in enumerate(x["rows"])
        if all(clean(r[col]) == val for col, val in filters)
    ], 0


def parse_rows(x, text, role):
    if role == "plan":
        return parse_sql(x, text)
    if clean(text) == "none":
        return [], 0
    n = len(x["rows"])
    a, b = {"left": (0, n // 2), "right": (n // 2, n)}.get(role, (0, n))
    got = []
    extra = 0
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        key, sep, val = line.partition("|")
        if not sep or not key.strip().isdigit() or not a < int(key) <= b or not clean(val):
            extra += 1
            continue
        got.append((int(key), clean(val)))
    return got, extra


def requests(x):
    if x["kind"] == "live":
        t = x["text"]
        yield Request("direct", LIVE + "\n\n" + t + "\n\nCounts:", ALL)
        plan = (
            LIVE
            + "\n\n"
            + t
            + "\n\nA keyword counter produced the following rough counts. Check and correct them against the commentary.\n"
            + render_counts(rules(t))
            + "\nCorrected counts:"
        )
        yield Request("plan", plan, FINAL)
        for part, role in zip(divide(t)[0], ("left", "right")):
            yield Request(
                role,
                LIVE
                + " This is one segment. Count events only in this segment, ignore scores carried in from earlier play.\n\n"
                + part
                + "\n\nSegment counts:",
                FINAL,
                128,
            )
    elif x["kind"] == "sql":
        n = len(x["rows"])
        for role, msg, a, b in [
            ("direct", SQL, 0, n),
            ("plan", EXPR, 0, n),
            ("left", SQL, 0, n // 2),
            ("right", SQL, n // 2, n),
        ]:
            q = msg + "\n\n" + table_text(x, a, b) + "\n\nQuestion: " + x["q"] + "\nResponse:"
            yield Request(
                role, q, ALL if role == "direct" else FINAL, 128 if role in ("left", "right") else 256
            )


def measure(x, replies, truth):
    if x["kind"] == "sql":
        got = []
        extra = 0
        for role, text in replies:
            report, k = parse_rows(x, text, role)
            got.extend(report)
            extra += k
        good = set((pos, value) for pos, value in truth)
        offer = len(got) + extra
        hit = len(good & set(got))
        return dict(
            y=int(hit == offer == len(good)),
            points=2 * hit / (len(good) + offer),
            hits=hit,
            offered=offer,
            expected=len(good),
        )
    sums = [0] * 16
    extra = 0
    for role, text in replies:
        parts, bad = score_pair(text)
        extra += bad
        sums = [a + b if a is not None and b is not None else None for a, b in zip(sums, parts)]
    return live_grade(sums, truth, extra)


def live_grade(sums, truth, extra=0):
    good = [int(a == b) for a, b in zip(sums, truth)]
    return dict(
        y=int(sum(good) == 16 and extra == 0),
        points=sum(good) / 16,
        hits=sum(good),
        expected=16,
        mae=sum(abs(a - b) for a, b in zip(sums, truth) if a is not None),
        missing=sums.count(None),
        observed=16 - sums.count(None),
        nonzero=sum(y for y, t in zip(good, truth) if t),
        possible=sum(t > 0 for t in truth),
        hard=sum(good[i] for i in (1, 2, 9, 10)),
    )
