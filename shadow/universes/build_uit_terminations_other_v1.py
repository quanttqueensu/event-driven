"""Build `uit_terminations_other_v1.csv`: the termination dates of closed-end unit trusts at three more sponsors.

    python3 -I shadow/universes/build_uit_terminations_other_v1.py <folder of accession.gz> <index.csv> \
        shadow/universes/uit_terminations_v1.csv shadow/universes/uit_terminations_other_v1.csv <built date>

WHY A SECOND FILE. `uit_terminations_v1.csv` is First Trust and Guggenheim by its own frozen rule, and two running books read it.
Adding sponsors there would change those books. Invesco, Advisors Disciplined Trust and SmartTrust go here, for a book of their own.

INPUT. The main document of each form 487 those sponsors filed from 2023-07-01, gzipped and named by accession number, and the EDGAR
form index rows that list them (form, sponsor, name, cik, filed, path). Both are fetched on the laptop through
scripts/data/edgar_client.py, which holds the desk's contact header; this file opens no connection.

WHAT IS READ. These sponsors print layouts the first builder's rules do not fit, and Invesco prints no tickers.
  * A trust is written only when its holding rows add to the total its schedule prints (within 0.3%); a closed-end trust that does not
    add up stops the build by name, so a missed row cannot pass unseen.
  * A trust is a closed-end trust when more than half of its holding rows are closed-end funds, the rule of the first calendar.
  * An Invesco fund name takes the ticker that another prospectus prints beside the same name, else the one in ALIAS (names two
    sponsors spell differently). A name with none, or with two, stops the build.
  * Checked on 2026-12-24 against market closes: the price a prospectus prints beside a fund is that ticker's close at the deposit
    date in 1,296 of the 1,298 rows where a close was at hand. The other two are both MMT, off by one constant factor.

COVERAGE. 460 forms 487 were listed and 348 fetched; the 112 not fetched were all filed on or after 2026-01-29. Of the 348, the folder
holds the 88 that print a closed-end schedule (a "Closed-End Funds" heading or a fund strategy of that name) for more than a quarter of a trust. The shortest term seen is 15 months, so a trust missing for that reason
ends in late April 2027 at the earliest.
"""
import sys,re,gzip,glob,pickle,datetime as dt; 
from collections import Counter,defaultdict
import csv,html
D=r"([A-Z][a-z]+ \d{1,2}, \d{4})"
KIND=re.compile(r"(Closed-End Funds?|Common Stocks?|Business Development Compan(?:y|ies)|Exchange-Traded Funds?|Equity Securities|Preferred (?:Stocks|Securities)|Real Estate Investment Trusts?|Master Limited Partnerships?)\b[^|]{0,8}[—–-]\s*[\d.]+\s?%",re.I)
KINDC=re.compile(KIND.pattern.replace(" ",""),re.I)
INT=re.compile(r"\d{1,3}(?:,\d{3})*|\d{1,6}"); NUM=re.compile(r"\$?\s*[\d,]+(?:\.\d+)?\s*%?")
num=lambda s: float(re.sub(r"[^\d.]","",s))
def cells(x):
    c=[re.sub(r"^\$\s*","",z.strip()) for z in x.split("|")]
    c=[z for z in c if z and z not in "$%"]
    while c and re.fullmatch(r"[*+#†‡\s]+",c[0]): c=c[1:]
    if c: c[0]=re.sub(r"^[*+#†‡\s]+","",c[0])
    return c
def parse(f):
    L=rows(gzip.open(f,"rt").read()); T=[]; cur=None; pend=None
    for i,x in enumerate(L):
        m=re.match(r"(?:Mandatory )?Termination [Dd]ate\s*[:|]?\s*\|?\s*"+D,x)
        if m:
            dep=None
            for y in L[max(0,i-3):i+4]:
                k=re.search(r"(?:Initial Date of Deposit|Inception date)\s*[:|]?\s*\|?\s*"+D,y,re.I)
                if k: dep=k.group(1)
            cur=dict(term=m.group(1),dep=dep,h=[],total=None,name="",line=i,done=False); T.append(cur); pend=None; kind=None; continue
        if cur is None or cur["done"]: continue
        c=cells(x)
        if not c: continue
        k=KIND.match(c[0]) or KIND.match(x) or KINDC.match(re.sub(r"\s","",x))
        if k and not INT.fullmatch(c[0]): kind=re.sub(r"\s","",k.group(1).lower()); pend=None; continue
        if pend and not INT.fullmatch(c[0]) and len(c)>=2: c=[pend[0],pend[1]+" "+c[0]]+c[1:]
        if INT.fullmatch(c[0]) and len(c)>=2 and re.search(r"[A-Za-z]{2}",x):
            v=[num(z) for z in c[2:] if NUM.fullmatch(z)]; n=num(c[0])
            if len(v)>=2 and abs(n*v[-2]-v[-1])<=max(2,.02*v[-1]):
                tk=[z for z in c[1:] if re.fullmatch(r"[A-Z]{1,5}(?:[./][A-Z])?",z)]
                nm=[z for z in c[1:] if not NUM.fullmatch(z) and z not in tk]
                if not cur["h"]:
                    b=[y for y in L[max(0,i-22):i] if re.search(r"(Portfolio|Trust|SERIES|Series)",y,re.I) and (re.search(r"\d",y) or re.search(r"Portfolio,?$",y)) and "|" not in y and len(y)<140 and not re.search("inception date|page",y,re.I)]; cur["name"]=" / ".join(dict.fromkeys(y for y in b if y!="Portfolio" and y[0]!="#"))
                cur["h"].append(dict(sh=int(n),fund=re.sub(r"\s*\(\d+\)|[*+†]","",nm[0]).strip() if nm else "",sym=tk[0] if tk else "",px=v[-2],cost=v[-1],kind=kind)); pend=None; continue
            if len(c)==2: pend=c; continue
        pend=None
        if cur["h"]:
            v=[num(z) for z in c if NUM.fullmatch(z) and re.search(r"\d",z)]; s=sum(h["cost"] for h in cur["h"])
            if len(v)==len(c) and v and abs(v[-1]-s)<=.003*s+2 and len(cur["h"])>=5: cur["total"]=v[-1]; cur["done"]=True
            elif re.match(r"(See )?Notes to Portfolio",x,re.I) and len(cur["h"])>=5:
                cur["done"]=True; cur["near"]=[y for y in L[i-3:i]]
    return T
def rows(t):
    t=re.sub(r"(?is)<(style|script).*?</\1>","",t)
    def row(m):
        c=[re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>"," ",x)).replace("\xa0"," ").replace("\u200b","")).strip() for x in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>",m.group(1))]
        c=[x for x in c if x and x not in("$","%")]
        return "\n\x01"+" | ".join(c)+"\n" if c else "\n"
    t=re.sub(r"(?is)<tr[^>]*>(.*?)</tr>",row,t); out=[]
    for p in re.split(r"(\n\x01[^\n]*\n)",t):
        if p.startswith("\n\x01"): out.append(p[2:].strip()); continue
        p=re.sub(r"\s+"," ",p)
        p=re.sub(r"(?i)<br[^>]*>|</?(p|div|table|h\d)\b[^>]*>","\n",p); p=html.unescape(re.sub(r"<[^>]+>","",p)).replace("\xa0"," ").replace("\u200b","")
        out+=[re.sub(r"\s+"," ",x).strip() for x in p.split("\n")]
    return [x for x in out if x]
def norm(s):
    s=s.lower().replace("&"," and ").replace("’","'"); s=re.sub(r"[^a-z0-9 ]"," ",s.replace("'",""))
    s=re.sub(r"\b(inc|the|fd|ltd|limited|llc|corp|corporation)\b"," ",s); return " ".join(s.split())
ALIAS={"BlackRock ESG Capital Allocation Trust":"ECAT","Eaton Vance Senior Floating Rate Fund":"EFR","Eaton Vance Senior Floating-Rate Fund":"EFR","First Trust High Yield Opportunities 2027 Term Fund":"FTHY","BlackRock Capital Allocation Trust":"BCAT","Madison Covered Call & Equity Strategy Fund":"MCN","BlackRock Health Sciences Term Trust":"BMEZ","Voya Emerging Markets High Income Dividend Equity Fund":"IHD","MainStay MacKay DefinedTerm Municipal Opportunities Fund":"MMD","First Trust MLP & Energy Income Fund":"FEI","Nuveen Preferred & Income Securities Fund":"JPS","First Trust Dynamic Europe Equity Income Fund":"FDEU","First Trust New Opportunities MLP & Energy Fund":"FPL","Columbia Seligman Premium Technology Growth Func Inc":"STK","Nuveen Real Estate Income Fund Real Estate Income Fund":"JRS","abrdn Life Sciences":"HQL","BNY Mellon Alcentra Global Credit Income 2024 Target Term Fund, Inc.":"DCF","BlackRock California Municipal Income Trust":"BFZ"}

SPONSOR={"INVESCO":"Invesco","ADT":"Advisors Disciplined Trust","SMART":"SmartTrust"}
FIRST_TERMINATION="2026-12-28"

def build(folder,index,desk,out,built):
    P={f.split("/")[-1][:-3]:parse(f) for f in sorted(glob.glob(folder+"/*.gz"))}
    M=defaultdict(Counter)
    for r in csv.DictReader(open(desk)): M[norm(r["fund"])][r["symbol"]]+=1
    ce=lambda t,h: "Closed-End Strategy" in t["name"] or (h["kind"] or "").startswith("closed-end")
    for T in P.values():
        for t in T:
            for h in t["h"]:
                if h["sym"] and ce(t,h): M[norm(h["fund"])][h["sym"]]+=1
    idx={r["path"].rsplit("/",1)[-1][:-4]:r for r in csv.DictReader(open(index))}
    day=lambda s: dt.datetime.strptime(s,"%B %d, %Y").date().isoformat(); R=[]
    for a,T in P.items():
        r=idx[a]
        for t in T:
            if not t["h"]: raise SystemExit(f"{a}: no holding row read for the trust ending {t['term']}, so it cannot be classed")
            hs=[h for h in t["h"] if ce(t,h)]
            if len(hs)<=len(t["h"])/2: continue
            if day(t["term"])<FIRST_TERMINATION: continue
            if not t["total"]: raise SystemExit(f"{a} {t['name']}: the rows do not add to the printed total")
            tot=sum(h["cost"] for h in t["h"])
            for h in hs:
                s=h["sym"] or ALIAS.get(h["fund"])
                if not s:
                    c=M.get(norm(h["fund"]))
                    if not c or len(c)>1: raise SystemExit(f"{a} {t['name']}: no single ticker for {h['fund']!r}: {c}")
                    s=next(iter(c))
                R.append(dict(sponsor=SPONSOR[r["sponsor"]],series=r["name"],trust=t["name"],cik=r["cik"],accession=a,url="https://www.sec.gov/Archives/"+r["path"],filed=r["filed"],deposit_date=day(t["dep"]),termination_date=day(t["term"]),trusts_in_filing=len([x for x in T if x["h"]]),symbol=s,fund=h["fund"],pct=round(100*h["cost"]/tot,2),shares=h["sh"],built=built))
    with open(out,"w",newline="") as f:
        w=csv.DictWriter(f,list(R[0]),lineterminator="\n"); w.writeheader(); w.writerows(R)
    print(len(R),"rows",len({(x["accession"],x["trust"]) for x in R}),"trusts")

if __name__=="__main__": build(*sys.argv[1:6])
