import json
from pathlib import Path
from itertools import product
VA="Virginia Declaration of Rights (1776), https://avalon.law.yale.edu/18th_century/virginia.asp"
FR="Declaration of the Rights of Man (1789), https://avalon.law.yale.edu/18th_century/rightsof.asp"
US="US Bill of Rights (1791), https://www.archives.gov/founding-docs/bill-of-rights-transcript"
UD="Universal Declaration of Human Rights (1948), https://www.un.org/en/about-us/universal-declaration-of-human-rights"
EU="European Convention, Protocol 1 (1952), https://www.echr.coe.int/documents/d/echr/convention_eng"
UN="UN Charter (1945), https://www.un.org/en/about-us/un-charter/full-text"
NA="North Atlantic Treaty (1949), https://www.nato.int/cps/en/natohq/official_texts_17120.htm"
RF="Refugee Convention (1951), https://www.unhcr.org/sites/default/files/2025-02/1951-refugee-convention-1967-protocol.pdf"
M="MMLU high_school_world_history, test row "
raw=json.loads(Path("../raw/high_school_world_history.json").read_text())["rows"]
def clip(i,s):
    assert s in raw[i]["row"]["question"]
    return s
# Each option pairs one interpretation of A with one interpretation of B.
cases=[
("property","公共征用","the means of acquiring and possessing property","nor shall private property be taken for public use, without just compensation","previously and equitably indemnified","Which interest does A protect, and what feature of the payment does B make explicit?","holding assets","participating in elections","the fairness of compensation without specifying its timing","the fairness of compensation together with its timing",[VA+" I",US+" V",FR+" XVII"]),
("press","出版自由","Congress shall make no law ... abridging the freedom of speech, or of the press","one of the great bulwarks of liberty","responsible for such abuses of this freedom as shall be defined by law","What does A protect, and which aspect of that protection does B emphasize?","public expression","private correspondence","its role in preserving political freedom","legal responsibility when the freedom is misused",[US+" I",VA+" XII",FR+" XI"]),
("faith","宗教自由","No one shall be disquieted on account of his opinions, including his religious views","respecting an establishment of religion, or prohibiting the free exercise thereof","can be directed only by reason and conviction, not by force or violence","What does A safeguard, and from what angle does B defend religious liberty?","holding religious opinions","financing religious institutions","limits on the legislature's authority over religion","the way genuine religious conviction arises",[FR+" X",US+" I",VA+" XVI"]),
("asylum","庇护保障","Everyone has the right to life, liberty and security of person.","to seek and to enjoy in other countries asylum from persecution","No Contracting State shall expel or return ... a refugee ... to the frontiers of territories where his life or freedom would be threatened","Which interest appears in A, and whose conduct does B describe?","personal security","ownership of property","the person pursuing protection abroad","the receiving state deciding whether to send someone back",[UD+" 3",UD+" 14",RF+" 33(1)"]),
("education","教育选择","No person shall be denied the right to education.","Parents have a prior right to choose the kind of education that shall be given to their children.","respect the right of parents to ensure such education and teaching in conformity with their own religious and philosophical convictions","What is guaranteed in A, and what does B emphasize about the parents' role?","access to education","a common curriculum","priority in choosing the kind of schooling","respect for the convictions guiding that schooling",[EU+" art. 2",UD+" 26(3)",EU+" art. 2"]),
("security","集体安全","To maintain international peace and security","The Parties will consult together whenever, in the opinion of any of them ... security of any of the Parties is threatened","The Security Council shall determine the existence of any threat to the peace","What goal is stated in A, and what procedure for recognizing a danger is emphasized in B?","international peace","economic integration","a member's assessment prompts a common discussion","a designated collective body makes the determination",[UN+" 1",NA+" 4",UN+" 39"]),
("union","非洲独立后的合作",clip(0,"Without peace our independence means little."),clip(13,"It will command respect from a world that has regard only for size and influence."),clip(57,"We have been too busy nursing our separate states to understand fully the basic need for union, rooted in common purpose, common planning and common endeavour."),"What condition does A link to independence, and what argument for union does B emphasize?","peace","uniform government institutions","the weight a union would carry with outside powers","the capacity to plan and act together",[M+"0 Sukarno 1955",M+"13 Nkrumah 1961",M+"57 Nkrumah 1963"]),
("equality","平权运动的着力点",clip(22,"a fully equal partnership of the sexes"),clip(22,"bring women into full participation in the mainstream of American society now"),clip(22,"eliminating the social pressures on men and women to conform to narrowly defined gender roles"),"What is A's objective, and which route toward it does B emphasize?","equality between the sexes","independence from political parties","opening existing institutions to full participation","changing expectations about how each sex should behave",[M+"22 NOW 1966",M+"22 NOW 1966",M+"22 Gay Liberation Front 1971"])]
rows=[];sources=[]
for n,(k,title,a,b,c,q,ax,ay,bx,by,refs) in enumerate(cases):
    choices=list(product([ax,ay],[bx,by]))
    # Balance the answer letters in each version. Vary the direction of the switch.
    first=n%4;second=(first+(1 if n<4 else 3))%4
    order=[None]*4; order[first]=0;order[second]=1
    rest=iter([2,3] if n%2==0 else [3,2]);order=[next(rest) if i is None else i for i in order]
    for v,p in enumerate([b,c]):
        rows.append(dict(id=f"{k}/{v+1}",question=f"Document A: {a}\nDocument B: {p}\n{q}",choices=[f"A: {choices[i][0]}; B: {choices[i][1]}." for i in order],gold=order.index(v)))
    sources.append(dict(case=k,title=title,A=refs[0],B1=refs[1],B2=refs[2]))
for name,data in [("items",rows),("sources",sources)]:
    Path(name+".jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in data))
