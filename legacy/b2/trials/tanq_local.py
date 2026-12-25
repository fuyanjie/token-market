"""Extract unambiguous key-value facts from article headings without a model call."""

from market82.tables import Table, key


def local(x):
    out = Table()
    cols = {key(a): a for a in x["attributes"]}
    for doc in x["docs"]:
        pieces = doc.split(" · ")
        title = key(pieces[0])
        if len(pieces) < 2:
            continue
        for line in pieces[1].split(" ; "):
            label, eq, value = line.partition(" = ")
            if eq and key(label) in cols:
                out.add(title, [cols[key(label)]], [value])
    return out
