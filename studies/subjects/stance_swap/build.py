"""Four paired orders; citations are retained in the manifest, outside model prompts."""
import itertools,json
from pathlib import Path
cases=[
("republic","We the People of the United States, in Order to form a more perfect Union","Extend the sphere, and you take in a greater variety of parties and interests","In a republic, the manners, sentiments, and interests of the people should be similar.","What political goal does A name, and how does B view diversity within a republic?","closer union","separate national governments","a benefit of a larger republic","a reason to prefer a more homogeneous republic",
"U.S. Constitution, 1787|https://www.archives.gov/founding-docs/constitution-transcript","Madison, Federalist 10, 1787|https://teachingamericanhistory.org/library/document/federalist-10/","Brutus I, 1787|https://teachingamericanhistory.org/document/brutus-i/"),
("equality","We hold these truths to be self-evident, that all men are created equal","a new nation conceived in liberty, and dedicated to the proposition that all men are created equal","its corner-stone rests, upon the great truth that the negro is not equal to the white man","What principle does A state, and how does B relate political founding to that principle?","human equality","inherited social ranks","treats equality as a founding commitment","grounds the political order in racial hierarchy",
"Declaration of Independence, 1776|https://www.archives.gov/founding-docs/declaration-transcript","Lincoln, Gettysburg Address, 1863|https://www.nps.gov/linc/learn/historyculture/gettysburgaddress.htm","Stephens, Cornerstone Speech, 1861|https://www.nps.gov/common/uploads/teachers/lessonplans/Pickett-s_Charge_Guide-508.pdf"),
("league","The Members of the League undertake to respect and preserve as against external aggression the territorial integrity and existing political independence of all Members","Article ten is the heart of the whole matter.","The United States assumes no obligation to preserve the territorial integrity or political independence of any other country","What duty does A describe, and how does B characterize Article Ten or the obligation it contains?","protecting member states against aggression","harmonizing member states' tariffs","places the article at the center of the covenant","reserves acceptance of the obligation",
"League Covenant, Article 10, 1919|https://teachingamericanhistory.org/document/opposing-the-league-of-nations/","Wilson, Pueblo speech, 1919|https://teachingamericanhistory.org/document/defending-the-league-of-nations-the-pueblo-speech/","Lodge reservations, 1919, excerpt; obligation conditional on authorization by Congress|https://teachingamericanhistory.org/document/the-senate-and-the-league-of-nations/"),
("munich","the settlement of the Sudeten German problem ... should be carried out by stages","a British Prime Minister has returned from Germany bringing peace with honor","we have sustained a total and unmitigated defeat","What does A prescribe, and how does B judge the diplomatic outcome?","a phased settlement","an immediate nationwide vote","presents the agreement as an honorable achievement","describes the agreement as a defeat",
"Munich Agreement, 1938, introductory description replaced by clause 1 below|https://avalon.law.yale.edu/imt/munich1.asp","Chamberlain, 1938|https://encyclopedia.ushmm.org/content/en/article/neville-chamberlain","Churchill, Commons, 1938|https://hansard.parliament.uk/Commons/1938-10-05/debates/25851755-dbcd-4704-9334-fdf2574d6453/PolicyOfHisMajestySGovernment")]
rows=[]; sources=[]
for n,(key,a,b,c,q,ax,ay,bx,by,*refs) in enumerate(cases):
    if key=="munich":
        a="The evacuation will begin on 1st October. ... the evacuation of the territory shall be completed by the 10th October"
        refs[0]="Munich Agreement, clauses 1–2, 1938|https://avalon.law.yale.edu/imt/munich1.asp"
    opts=list(itertools.product([ax,ay],[bx,by]))
    perm=[[0,1,2,3],[2,0,1,3],[2,3,0,1],[1,2,3,0]][n]
    for v,passage in enumerate((b,c)):
        rows.append(dict(id=f"{key}/{v+1}",question=f"Document A: {a}\nDocument B: {passage}\n{q}",choices=[f"A: {opts[i][0]}; B: {opts[i][1]}." for i in perm],gold=perm.index(v)))
    sources.append(dict(case=key,A=refs[0],B1=refs[1],B2=refs[2]))
for filename,data in [("items",rows),("sources",sources)]:
    Path(filename+".jsonl").write_text("".join(json.dumps(x)+"\n" for x in data))
