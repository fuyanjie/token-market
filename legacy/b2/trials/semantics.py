"""Cosine similarity to training questions of the same type, in training-deck order."""

from trials.paths import WORK, load


def attach(cards, split):
    ref = load(WORK / f"similarity-{split}.json")
    for card in cards:
        vector = ref[card["source"]]
        assert len(vector) == 24
        card["task"]["similarity"] = vector


def subjects(split):
    for dataset in ("active", "extra", "papers", "tanq"):
        for key, c in load(WORK / f"{split}_{dataset}.json").items():
            yield key, c["kind"], c["q"]
