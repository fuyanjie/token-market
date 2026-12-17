"""Qasper 0.3. Select evidence before buying the answer or order both in one call."""

from collections import Counter


import re

import string


from market82.catalog import ALL, FINAL, READ

from trials.orders import Request


def norm(s):
    return " ".join(s.strip().split())


def render(x, selected):
    return "\n\n".join("[" + str(i) + "] " + x["full"][str(i)] for i in selected)


def offers(x):
    text = render(x, [int(i) for i in x["passages"]])
    end = "\n\n" + text + "\n\nQuestion: " + x["q"] + "\nResponse:"
    full_end = "\n\n" + render(x, [int(i) for i in x["full"]]) + "\n\nQuestion: " + x["q"] + "\nResponse:"
    prompt = (
        "Read these numbered paragraphs from a research paper. Return a short answer copied from the paper. "
        "Separate multiple spans with commas. Cite only paragraphs needed to support it, using their numbers. "
        "Use exactly two lines and no other text. "
    )
    yield Request(
        "direct",
        prompt
        + "First line: ANSWER: followed by the answer. Second line: EVIDENCE: followed by space-separated paragraph numbers."
        + end,
        ALL,
    )
    yield Request(
        "plan",
        prompt
        + "First line: EVIDENCE: followed by space-separated paragraph numbers. Second line: ANSWER: followed by the answer."
        + full_end,
        FINAL,
    )
    yield Request(
        "read",
        "Which paragraphs are needed to answer the question about this research paper? "
        "Give only their paragraph numbers separated by spaces, up to four. No explanation." + full_end,
        READ,
        96,
    )

    yield Request("skim", second(x, x["ranking"][:3]).prompt, FINAL)


def ids(line):
    return list(dict.fromkeys(map(int, re.findall(r"(?<!\w)[0-9]+(?!\w)", line))))


def fields(text):
    lines = [l.strip(" *#\t") for l in text.splitlines() if l.strip()]
    ans = next((l.partition(":")[2].strip(" *\t") for l in lines if l.lower().startswith("answer:")), "")
    cites = next((ids(l.partition(":")[2]) for l in lines if l.lower().startswith("evidence:")), [])
    return ans, cites


def pick(x, text):
    candidates = ids(text)
    return [i for i in candidates if str(i) in x["full"]][:4]


def second(x, chosen):
    prompt = (
        "Use these numbered paragraphs from a research paper. Return the shortest correct answer copied from them. "
        "Separate multiple spans with commas. Give no paragraph numbers or explanation.\n\n"
        + render(x, chosen)
        + "\n\nQuestion: "
        + x["q"]
        + "\nAnswer:"
    )
    return Request("solve", prompt, FINAL, 160)


def answer_tokens(text):
    s = text.lower().translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\b(a|an|the)\b", " ", s).split()


def overlap(a, b):
    matched = sum((Counter(a) & Counter(b)).values())
    return 2 * matched / (len(a) + len(b)) if matched else 0.0


def grade(ans, selected, refs):
    scores = [
        (overlap(answer_tokens(ans), answer_tokens(r["answer"])), overlap(selected, r["evidence"]))
        for r in refs
    ]
    combined = max(a * e for a, e in scores)
    return dict(
        y=int(combined == 1),
        points=combined,
        answer=max(a for a, e in scores),
        support=max(e for a, e in scores),
    )


def reachable(key, x, bank, mixed):
    from trials.continue_orders import attainable

    request = list(offers(x))[2]
    for limit in ("open", "equal"):
        for value in attainable(request, bank, READ if mixed else ("q4",), limit):
            yield limit, value, pick(x, value)
