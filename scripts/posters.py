"""Public TMDb artwork path cache; no secrets or personal data written."""
import concurrent.futures, json, os, re, urllib.request, urllib.parse
from pathlib import Path
INDEX=Path("data/posters.json")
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
def lookup(k,key):
    media,ident=k.split(":")
    try:
        q=urllib.parse.urlencode({"api_key":key,"language":"es-ES"})
        with urllib.request.urlopen(f"https://api.themoviedb.org/3/{media}/{ident}?{q}",timeout=6) as r:
            p=json.load(r).get("poster_path")
        return k,p if isinstance(p,str) and VALID.fullmatch(p) else None
    except Exception: return k,None
def load_index():
    if not INDEX.exists(): return {}
    raw=json.loads(INDEX.read_text())
    return {k:v for k,v in raw.items() if KEY.fullmatch(k) and isinstance(v,str) and VALID.fullmatch(v)}
def main():
    key=os.environ.get("TMDB_API_KEY")
    if not key: print("Posters: key unavailable; previous cache unchanged");return
    cache=load_index()
    feeds=[json.loads(EXTRA.read_text())]
    try:
        with urllib.request.urlopen(ESTRENES,timeout=10) as r:
            raw=r.read(5000001)
            if len(raw)<=5000000: feeds.append(json.loads(raw))
    except Exception: print("Posters: Estrenes unavailable; previous cache retained")
    needed=list(dict.fromkeys(k for feed in feeds for k in targets(feed) if k not in cache))[:LIMIT]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for k,path in pool.map(lambda k:lookup(k,key),needed):
            if path: cache[k]=path
    tmp=INDEX.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache,ensure_ascii=False,sort_keys=True)+"\n")
    tmp.replace(INDEX)
    print("Posters: cached",len(cache),"attempted",len(needed))
if __name__=="__main__":main()
