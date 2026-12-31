"""Public TMDb artwork path cache; no secrets or personal data written."""
import concurrent.futures, json, os, re, urllib.request, urllib.parse
from datetime import date, timedelta
from pathlib import Path
INDEX=Path("data/posters.json")
YEARS=Path("data/years.json")
EXTRA=Path("data/novetats.json")
ESTRENES="https://raw.githubusercontent.com/perappsia-droid/Estrenes/main/data/estrenos.json"
VALID=re.compile(r"^/[A-Za-z0-9_-]+\.(jpg|png|webp)$")
KEY=re.compile(r"^(tv|movie):[1-9][0-9]{0,10}$")
LIMIT=300
QUALITY_VERSION=1
PROVIDER_REFRESH_DAYS=7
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
    genres=d.get("genres") if isinstance(d.get("genres"),list) else []
    ids=sorted({g["id"] for g in genres if isinstance(g,dict) and type(g.get("id")) is int and g["id"]>0})
    names=list(dict.fromkeys(g["name"] for g in genres if isinstance(g,dict) and isinstance(g.get("name"),str) and 0<len(g["name"])<=80))[:20]
    meta={"year":y,"end":end if y and end and end>=y else None,"seasons":seasons,
          "qualityVersion":QUALITY_VERSION,"genreIds":ids,"genreNames":names,
          "language":d.get("original_language") if isinstance(d.get("original_language"),str) and re.fullmatch(r"[a-z]{2,3}",d["original_language"]) else None,
          "adult":d.get("adult") if type(d.get("adult")) is bool else None,
          "tvType":d.get("type") if media=="tv" and isinstance(d.get("type"),str) and len(d["type"])<=60 else None,
          "metadataChecked":date.today().isoformat()}
    # TMDb does not always designate a principal country. Preserve the first
    # origin country (or first listed production country if origin is absent).
    origin=d.get("origin_country")
    production=d.get("production_countries")
    first=origin[0] if isinstance(origin,list) and origin else None
    if not (isinstance(origin,list) and origin) and isinstance(production,list) and production and isinstance(production[0],dict):
        first=production[0].get("iso_3166_1")
    if isinstance(first,str) and re.fullmatch(r"[A-Z]{2}",first):
        meta["primaryCountry"]=first
    meta["countryVersion"]=1
    overview=d.get("overview")
    if isinstance(overview,str) and overview.strip():
        meta["overview"]=" ".join(overview.split())[:500]
    credits=d.get("credits")
    if isinstance(credits,dict) and isinstance(credits.get("cast"),list):
        cast=list(dict.fromkeys(x["name"].strip() for x in credits["cast"] if isinstance(x,dict) and isinstance(x.get("name"),str) and 0<len(x["name"].strip())<=100))[:3]
        if cast: meta["cast"]=cast
    meta["detailsVersion"]=1
    # A missing response is NOT evidence that a title is unavailable.
    providers=d.get("watch/providers")
    results=providers.get("results") if isinstance(providers,dict) else None
    if isinstance(results,dict):
        es=results.get("ES",{})
        if isinstance(es,dict) and isinstance(es.get("flatrate",[]),list):
            names=sorted({v["provider_name"].strip() for v in es.get("flatrate",[]) if isinstance(v,dict) and isinstance(v.get("provider_name"),str) and 0<len(v["provider_name"].strip())<=100})
            meta.update(esSubscriptionProviders=names,providersChecked=date.today().isoformat())
    return meta
def merge_metadata(old,new):
    merged={**old,**new}
    if not new.get("year") and old.get("year"): merged["year"]=old["year"]
    merged["seasons"]={**old.get("seasons",{}),**new.get("seasons",{})}
    # Failed or partial provider response must not erase the previous dated check.
    return merged
def metadata_due(meta, today=None):
    today=today or date.today()
    if meta.get("qualityVersion")!=QUALITY_VERSION: return True
    try: return date.fromisoformat(meta["providersChecked"])<=today-timedelta(days=PROVIDER_REFRESH_DAYS)
    except (ValueError,TypeError,KeyError): return True
def select_needed(all_keys,years,cache,requested,today=None):
    # Oldest successful metadata attempt first: avoid servicing a fixed prefix forever.
    today=today or date.today()
    def due(k):
        meta=years.get(k,{})
        return not meta.get("year") or metadata_due(meta,today) or bool(requested.get(k,set())-set(meta.get("seasons",{}))) or k not in cache
    return sorted((k for k in all_keys if due(k)),key=lambda k:(years.get(k,{}).get("metadataChecked") or "",))[:LIMIT]
def lookup(k,key):
    media,ident=k.split(":")
    try:
        q=urllib.parse.urlencode({"api_key":key,"language":"es-ES","append_to_response":"watch/providers,credits"})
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
    needed=select_needed(all_keys,years,cache,requested)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for k,path,meta in pool.map(lambda k:lookup(k,key),needed):
            if path: cache[k]=path
            if meta is not None: years[k]=merge_metadata(years.get(k,{}),meta)
    tmp=INDEX.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache,ensure_ascii=False,sort_keys=True)+"\n")
    tmp.replace(INDEX)
    tmp=YEARS.with_suffix(".tmp")
    tmp.write_text(json.dumps(years,ensure_ascii=False,sort_keys=True)+"\n")
    tmp.replace(YEARS)
    print("Posters: cached",len(cache),"attempted",len(needed))
if __name__=="__main__":main()
