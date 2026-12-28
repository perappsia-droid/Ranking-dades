"""Public TMDb artwork path cache; no secrets or personal data written."""
import concurrent.futures, json, os, re, urllib.request, urllib.parse
from datetime import date
from pathlib import Path
INDEX=Path("data/posters.json")
YEARS=Path("data/years.json")
EXTRA=Path("data/novetats.json")
ESTRENES="https://raw.githubusercontent.com/perappsia-droid/Estrenes/main/data/estrenos.json"
VALID=re.compile(r"^/[A-Za-z0-9_-]+\.(jpg|png|webp)$")
KEY=re.compile(r"^(tv|movie):[1-9][0-9]{0,10}$")
LIMIT=300
def targets(feed):
    # Current week then latest history. All seasons of a series share its artwork.
    for w in [feed,*reversed(feed.get("historico",[]))]:
        for family,media in (("series","tv"),("cine","movie")):
            for r in w.get(family,[]):
                k=f"{media}:{r.get('tmdb_id','')}"
                if KEY.fullmatch(k): yield k
def original_year(value):
    try:
        if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value): return None
        y=date.fromisoformat(value).year
        return y if 1870<=y<=2100 else None
    except ValueError: return None
def metadata(media,d):
    y=original_year(d.get("first_air_date" if media=="tv" else "release_date"))
    end=original_year(d.get("last_air_date")) if media=="tv" and d.get("status") in ("Ended","Canceled") else None
    seasons={}
    if media=="tv":
        for season in d.get("seasons",[]) or []:
            n=season.get("season_number")
            sy=original_year(season.get("air_date"))
            if isinstance(n,int) and n>=0 and sy: seasons[str(n)]=sy
    return {"year":y,"end":end if y and end and end>=y else None,"seasons":seasons}
def lookup(k,key):
    media,ident=k.split(":")
    try:
        q=urllib.parse.urlencode({"api_key":key,"language":"es-ES"})
        with urllib.request.urlopen(f"https://api.themoviedb.org/3/{media}/{ident}?{q}",timeout=6) as r:
            d=json.load(r)
            p=d.get("poster_path")
        return k,p if isinstance(p,str) and VALID.fullmatch(p) else None,metadata(media,d)
    except Exception: return k,None,None
def load_index():
    if not INDEX.exists(): return {}
    raw=json.loads(INDEX.read_text())
    return {k:v for k,v in raw.items() if KEY.fullmatch(k) and isinstance(v,str) and VALID.fullmatch(v)}
def main():
    key=os.environ.get("TMDB_API_KEY")
    if not key: print("Posters: key unavailable; previous cache unchanged");return
    cache=load_index()
    years=json.loads(YEARS.read_text()) if YEARS.exists() else {}
    feeds=[json.loads(EXTRA.read_text())]
    try:
        with urllib.request.urlopen(ESTRENES,timeout=10) as r:
            raw=r.read(5000001)
            if len(raw)<=5000000: feeds.append(json.loads(raw))
    except Exception: print("Posters: Estrenes unavailable; previous cache retained")
    all_keys=list(dict.fromkeys(k for feed in feeds for k in targets(feed)))
    requested={}
    for feed in feeds:
        for week in [feed,*feed.get("historico",[])]:
            for row in week.get("series",[]):
                k=f"tv:{row.get('tmdb_id','')}"
                n=row.get("temporada")
                if KEY.fullmatch(k) and str(n).isdigit():
                    requested.setdefault(k,set()).add(str(n))
    def missing_season(k):
        return bool(requested.get(k,set())-set(years.get(k,{}).get("seasons",{})))
    needed=([k for k in all_keys if k not in years]+[k for k in all_keys if k in years and (missing_season(k) or k not in cache)])[:LIMIT]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for k,path,meta in pool.map(lambda k:lookup(k,key),needed):
            if path: cache[k]=path
            if meta is not None: years[k]=meta
    tmp=INDEX.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache,ensure_ascii=False,sort_keys=True)+"\n")
    tmp.replace(INDEX)
    tmp=YEARS.with_suffix(".tmp")
    tmp.write_text(json.dumps(years,ensure_ascii=False,sort_keys=True)+"\n")
    tmp.replace(YEARS)
    print("Posters: cached",len(cache),"attempted",len(needed))
if __name__=="__main__":main()
