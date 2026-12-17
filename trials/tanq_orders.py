"""TANQ commissions with a fixed public schema and no reference entity list."""

from trials.orders import Request

from market82.catalog import ALL, FINAL


COLUMN = ("attributesA", "attributesB")


def columns(x, role):
    props = x["attributes"]
    half = (len(props) + 1) // 2
    if role == COLUMN[0]:
        return props[:half]
    if role == COLUMN[1]:
        return props[half:]
    return props


def orders(x):
    for role in ("direct", "plan", "left", "right", *COLUMN):
        portion = role in ("left", "right")
        split = role not in ("direct", "plan")
        docs = x["docs"][int(role == "right") :: 2] if portion else x["docs"]
        pp = columns(x, role)
        lead = (
            "Prepare a compact table for a customer using the source notes. Include ALL qualifying entities, even if the question is worded in the singular. "
            "Apply the requested conversions and filters. "
        )
        if role == "plan":
            lead += "Identify relevant entities first and check each column internally before writing. "
        if portion:
            lead += "You have one part of the source files. Report the qualifying entities in your part. "
        if role in COLUMN:
            lead += "You have been assigned a subset of the columns. Return just the assigned columns for every qualifying entity. "
        spec = (
            "Each output line must be one row, separated by vertical bars, in this order: entity | "
            + " | ".join(pp)
            + ". Use the full entity name. Use a comma inside a cell for multiple values. Use ? for an unavailable value. "
            "No header, Markdown, justification, row numbers or citations. If no row qualifies, return NONE."
        )
        prompt = (
            lead
            + spec
            + "\n\nSource notes:\n"
            + "\n\n".join(docs)
            + "\n\nCustomer question: "
            + x["q"]
            + "\nColumns: entity | "
            + " | ".join(pp)
            + "\nTable:\n"
        )
        yield Request(role, prompt, ALL if role == "direct" else FINAL, 128 if split else 256)
