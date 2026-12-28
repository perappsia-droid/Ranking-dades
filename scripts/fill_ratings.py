"""Ranking only: fill missing film scores, never overwrite the existing feeds."""
import datetime as dt
import json
import os
import pathlib
import re
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "omdb-fill.json"
ESTRENES = "https://raw.githubusercontent.com/perappsia-droid/Estrenes/main/data/estrenos.json"
MAX_ATTEMPTS = 20
RECHECK_DAYS = 14
KEY_RE = re.compile(r"[1-9][0-9]*:tt[0-9]{7,}")

class StopProvider(Exception):
    pass

def day(value):
    try:
        return dt.date.fromisoformat(value)
    except (ValueError, TypeError):
        return None

def score(v, max_value):
    if type(v) not in (int,float) or not 0 <= v <= max_value:
        return None
    return v

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def fetch_json(url):
    opener=urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(url, headers={"Accept":"application/json"}),timeout=12) as res:
        body=res.read(5000001)
    if len(body)>5000000: raise ValueError("oversized")
    return json.loads(body)

def lookup(imdb,key):
    # Avoid logging URLs (the OMDb key is a query parameter).
    try:
        obj=fetch_json("https://www.omdbapi.com/?"+urllib.parse.urlencode({"i":imdb,"apikey":key}))
    except urllib.error.HTTPError as e:
        if e.code in (401,403,429): raise StopProvider("blocked-or-limited") from None
        raise ValueError("provider-http") from None
    if not isinstance(obj,dict): raise ValueError("provider-response")
    if obj.get("Response")!="True":
        error=str(obj.get("Error","")).lower()
        if any(s in error for s in ("limit","api key","unauthorized","invalid key")):
            raise StopProvider("blocked-or-limited")
        if "not found" in error: return {}
        raise ValueError("provider-response")
    if obj.get("imdbID")!=imdb or obj.get("Type")!="movie": raise ValueError("identity")
    ratings={x.get("Source"):x.get("Value") for x in obj.get("Ratings",[]) if isinstance(x,dict)}
    def parse(v,suffix):
        if not isinstance(v,str) or not v.endswith(suffix): return None
        n=v[:-len(suffix)] if suffix else v
        return float(n) if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",n) and float(n)<=100 else None
    rt=parse(ratings.get("Rotten Tomatoes"),"%")
    mc=parse(ratings.get("Metacritic"),"/100")
    raw=obj.get("Metascore")
    if isinstance(raw,str) and re.fullmatch(r"[0-9]{1,3}",raw) and int(raw)<=100: mc=int(raw)
    return {k:v for k,v in (("rt",rt),("mc",mc)) if v is not None}

def candidates(feeds):
    groups={}
    identities={}
    for feed in feeds:
        if not isinstance(feed,dict) or not isinstance(feed.get("cine"),list) or not isinstance(feed.get("historico",[]),list):
            raise ValueError("invalid feed")
        for w in [*feed.get("historico",[]),feed]:
            for row in w["cine"]:
                tmdb=str(row.get("tmdb_id","")); imdb=str(row.get("imdb_id",""))
                k=tmdb+":"+imdb
                if not KEY_RE.fullmatch(k): continue
                identities.setdefault(tmdb,set()).add(imdb)
                n=row.get("notas") or {}
                checked=day((row.get("ratings_dates") or {}).get("omdb"))
                g=groups.setdefault(k,{"rt":False,"mc":False,"checked":None})
                for field in ("rt","mc"):
                    g[field] |= score(n.get(field),100) is None
                if checked and (not g["checked"] or checked>g["checked"]): g["checked"]=checked
    return {k:g for k,g in groups.items() if len(identities[k.split(":")[0]])==1 and (g["rt"] or g["mc"])}

def update(feeds, previous, key, today, get=lookup):
    rows=dict(previous.get("rows",{}))
    if not key: return {"version":1,"state":"not-configured","checked":today.isoformat(),"attempted":0,"rated":0,"rows":rows}
    if previous.get("state")=="blocked-or-limited":
        return previous  # Owner must inspect and explicitly clear the block.
    if previous.get("checked")==today.isoformat(): return previous
    pending=[]
    for k,g in candidates(feeds).items():
        old=rows.get(k,{})
        checked=day(old.get("checked"))
        # Reuse the weekly OMDb lookup; no immediate redundant requests.
        check=max((d for d in (checked,g["checked"]) if d),default=None)
        if check and (today-check).days<RECHECK_DAYS: continue
        pending.append((check or dt.date.min,k))
    attempted=rated=0; state="ok"
    for _,k in sorted(pending)[:MAX_ATTEMPTS]:
        attempted+=1
        try:
            values=get(k.split(":")[1],key)
            if not isinstance(values,dict): raise ValueError("invalid")
        except StopProvider:
            state="blocked-or-limited";break
        except (ValueError, OSError, TypeError):
            state="partial";continue
        old=rows.get(k,{})
        notes={**old.get("ratings",{})}
        dates={**old.get("dates",{})}
        for field in ("rt","mc"):
            val=score(values.get(field),100)
            if val is not None:
                notes[field]=val;dates[field]=today.isoformat()
        rows[k]={"checked":today.isoformat(),"ratings":notes,"dates":dates}
        rated+=bool(values)
    return {"version":1,"state":state,"checked":today.isoformat(),"attempted":attempted,"rated":rated,"rows":rows}

def main():
    key=os.getenv("OMDB_API_KEY")
    today=dt.datetime.now(dt.timezone.utc).date()
    previous=json.loads(OUT.read_text()) if OUT.exists() else {}
    feeds=[fetch_json(ESTRENES),json.loads((ROOT/"data/novetats.json").read_text())]
    result=update(feeds,previous,key,today)
    OUT.parent.mkdir(exist_ok=True)
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n");tmp.replace(OUT)
    print("OMDb fill:",result["state"],"attempted",result["attempted"],"with score",result["rated"])
if __name__=="__main__":
    try: main()
    except Exception: raise SystemExit("OMDb fill failed; previous file retained") from None
