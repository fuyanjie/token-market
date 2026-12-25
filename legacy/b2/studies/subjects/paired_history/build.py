"""Build matched two-document attribution questions from the MMLU world-history excerpts."""
import json
import itertools
import random
from pathlib import Path

# Each pair gives the supported reading and a plausible competing reading for each document.
pairs=[
(0,13,"What contribution to peace does each speaker propose?","mobilizing Asian and African political and moral influence","forming a political union among Asian and African states","uniting African states to gain international influence","coordinating independent African voices without political union"),
(14,15,"What change does each writer consider necessary?","transforming agriculture to address rural polarization","expanding individual landholding to address rural polarization","revising inherited policies in light of foreign military advances","preserving inherited policies to offset foreign military advances"),
(57,98,"How is cooperation connected to security or development?","joint planning can address constraints that survive political independence","separate national planning can overcome the legacy of colonial rule","self-help and mutual aid build the capacity to resist attack","neutrality and disarmament provide the means to resist attack"),
(61,20,"How does each text justify the exercise of political authority?","a ruler should imitate ancestral virtue to retain heavenly favor","a ruler inherits heavenly favor irrespective of conduct","coercion against the republic's enemies is defended as justice","persuading the republic's enemies is favored over coercion"),
(79,81,"What role does division play in each author's argument?","discord among Rome's opponents benefits Rome","unity among neighboring tribes strengthens Roman security","unity across religious groups should accompany peaceful resistance","religious groups should pursue redress through separate campaigns"),
(2,23,"Which detail illustrates contact between communities in each account?","Muslims serve in important offices at the royal court","Muslim officials are confined to religious service outside the court","imported crops allow settlers to reproduce familiar diets","settlers rely on local crops because familiar varieties are absent")]
raw=json.loads(Path("../raw/high_school_world_history.json").read_text())["rows"]
old={r["question"].rsplit("\n",1)[0] for r in map(json.loads,Path("../items.jsonl").read_text().splitlines()) if r["domain"]=="history"}
rows=[]
for idx,(a,b,q,yes_a,no_a,yes_b,no_b) in enumerate(pairs):
    sources=[raw[i]["row"]["question"].rsplit("\n",1)[0] for i in (a,b)]
    assert not set(sources)&old
    opts=list(itertools.product([yes_a,no_a],[yes_b,no_b]))
    gold=opts[0];random.Random(340+idx).shuffle(opts)
    for name,visible in [("both",[0,1]),("a",[0]),("b",[1]),("none",[])]:
        prompt="\n".join("Document "+"AB"[i]+"\n"+sources[i].split("\n",1)[1] for i in visible)
        rows.append(dict(id=f"{a}-{b}/{name}",question=prompt+"\n"+q+" Select the pair that accurately represents both documents.",choices=[f"A: {x}. B: {y}." for x,y in opts],gold=opts.index(gold),source_rows=[a,b]))
Path("items.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
