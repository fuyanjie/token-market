"""LiveSum auditing orders. Return sentence identifiers; the customer counts them locally."""

import re


from market82.catalog import FINAL

from trials.extension import fragments, Request


SHOT = re.compile(
    r"\b(shot|shoots?|header|miss\w*|attempt\w*|crossbar|post|scores?|scored|goal|blocked|hits?|strikes?|heads?|wide|save\w*|net|penalty|high)\b",
    re.I,
)

FOUL = re.compile(
    r"\b(foul\w*|handball|dangerous|free kick|penalty|card|charged|offen\w*|illegal|challenge|trips?|tackle\w*)\b",
    re.I,
)

FIELDS = {"shots": ("AS", "HS"), "fouls": ("AF", "HF"), "events": ("AS", "HS", "AF", "HF")}

TARGET = {"AS": 1, "HS": 9, "AF": 2, "HF": 10}


def candidates(x, role):
    sel = {"shots": [SHOT], "fouls": [FOUL], "events": [SHOT, FOUL]}[role]
    return {i: s for i, s in enumerate(fragments(x["text"]), 1) if any(rx.search(s) for rx in sel)}


def review_prompt(x, role):
    tags = FIELDS[role]
    text = "Identify the numbered sentences describing actual events in this match. A is Away Team and H is Home Team. "
    if "AS" in tags:
        text += "S is a shot by that team, including a goal, a header, or a saved, blocked or missed attempt. Ignore score updates. "
    if "AF" in tags:
        text += "F is a foul committed by that team, including handball and dangerous play. A free kick won is not a foul committed. Ignore repeat mentions in cards. "
    text += (
        "Use the sentence numbers below, one per event. Repeat a number only for two separate events. "
        "Return only these rows in this order: "
        + ", ".join(tags)
        + ". Each row has its code, a vertical bar, then space-separated sentence numbers or NONE. "
        "Example format: " + tags[0] + " | 2 9 11\n\n"
    )
    text += "\n".join(str(i) + " " + line for i, line in candidates(x, role).items())
    return text + "\n\nEvent rows:"


def extra_requests(x):
    for name in ("events", "shots", "fouls"):
        yield Request(name, review_prompt(x, name), FINAL, 256 if name == "events" else 128)


def parse(text, role, allowed):
    out = {}
    malformed = set()
    for line in text.splitlines():
        tag, sep, vals = line.partition("|")
        tag = tag.strip(" *").upper()
        if not sep or tag not in FIELDS[role]:
            continue
        if tag in out:
            malformed.add(tag)
            continue
        if vals.strip().lower() == "none":
            out[tag] = 0
        else:
            nums = vals.strip().replace(",", " ").split()
            if nums and all(k.isdigit() and int(k) in allowed for k in nums):
                out[tag] = len(nums)
    return {k: v for k, v in out.items() if k not in malformed}


def updated(base, corrections):
    amended = base.copy()
    for tag, value in corrections.items():
        amended[TARGET[tag]] = value
    return amended
