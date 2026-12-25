"""Query the common FanOutQA offline corpus. No question-to-page links are used."""

import gzip

import json

import re

import sqlite3

from functools import lru_cache

from trials.paths import FAN, WORK, table

STOP = set(
    "is are were was of that with what which when for from and but all each have the his who its how many every give name these their they has this had into known".split()
)


def terms(s):
    return list(
        dict.fromkeys(w for w in re.findall(r"[^\W_]+", s.casefold()) if len(w) > 2 and w not in STOP)
    )


@lru_cache
def index():
    path = WORK / "wiki.db"
    db = sqlite3.connect(path, timeout=90)
    if not db.execute("select name from sqlite_master where name='pages'").fetchone():
        db.execute("begin")
        db.execute("create virtual table pages using fts5(title,fragment)")
        files = sorted((FAN / "evidence").glob("*.json.gz"))
        names = set()
        n = 0
        nonempty = 0
        for path in files:
            with gzip.open(path, "rt") as f:
                x = json.load(f)
            if not x["wikitext"].strip():
                continue
            names.add(x["title"])
            nonempty += 1
            txt = re.sub(r"\s+", " ", x["wikitext"])
            rows = [(x["title"], txt[j : j + 630]) for j in range(0, len(txt), 560)]
            db.executemany("insert into pages values(?,?)", rows)
            n += len(rows)
        if not n:
            raise RuntimeError("Missing archived encyclopedia")
        db.commit()
        table("archive", [dict(files=len(files), nonempty=nonempty, titles=len(names), passages=n)])
    return db


@lru_cache(maxsize=12000)
def lookup(question, item="", k=8):
    relevant = terms(question)
    names = terms(item)[:9]
    if not (names or relevant):
        return []
    union = " OR ".join(f'"{t}"' for t in dict.fromkeys(names + relevant))
    query = (
        "select title,fragment from pages where pages match ? order by bm25(pages,3.0,1.0),rowid limit ?"
    )
    output = []
    titles = {}
    exprs = []
    if names:
        must = " AND ".join(f'"{t}"' for t in names)
        rest = [t for t in relevant if t not in names]
        if rest:
            exprs.append("(" + must + ") AND (" + " OR ".join(f'"{t}"' for t in rest) + ")")
        exprs.append(must)
    exprs.append(union)
    for expr in exprs:
        for title, fragment in index().execute(query, (expr, k * 5)):
            text = title + "\n" + fragment
            if text in output or (not item and titles.get(title, 0) >= 3):
                continue
            titles[title] = titles.get(title, 0) + 1
            output.append(text)
            if len(output) == k:
                return output
    return output
