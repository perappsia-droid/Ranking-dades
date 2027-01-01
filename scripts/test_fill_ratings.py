import datetime as dt
import unittest
from unittest.mock import patch
from fill_ratings import update, lookup, StopProvider, MAX_ATTEMPTS
TODAY=dt.date(2026,12,28)
def film(i,notes=None,checked=None,imdb=None):
    return {"tmdb_id":i,"imdb_id":imdb or f"tt{i:07}","notas":notes or {},"ratings_dates":{"omdb":checked}}
def feed(*rows): return {"cine":list(rows),"series":[]}
class TestFill(unittest.TestCase):
    def test_limit_no_duplicates(self):
        rows=[film(i) for i in range(1,40)]
        calls=[]
        def get(i,k): calls.append(i); return {"rt":0,"mc":75}
        r=update([feed(*rows),feed(*rows)],{},"fake",TODAY,get)
        self.assertEqual(len(set(calls)),MAX_ATTEMPTS)
        self.assertEqual(r["rated"],MAX_ATTEMPTS)
        self.assertEqual(r["rows"]["1:tt0000001"]["ratings"]["rt"],0)
        self.assertEqual(update([feed(*rows)],r,"fake",TODAY,get),r)
        self.assertEqual(len(calls),MAX_ATTEMPTS)
    def test_skip_recent_full_ambiguous(self):
        rows=[film(1,checked="2026-12-27"),film(2,{"rt":0,"mc":100}),film(3),film(3,imdb="tt9999999"),film(4)]
        calls=[]
        r=update([feed(*rows)],{},"fake",TODAY,lambda i,k:calls.append(i) or {})
        self.assertEqual(calls,["tt0000004"])
        self.assertEqual(r["rated"],0)
    def test_missing_preserves(self):
        old={"rows":{"1:tt0000001":{"checked":"2026-10-01","ratings":{"rt":88},"dates":{"rt":"2026-10-01"}}}}
        r=update([feed(film(1))],old,"fake",TODAY,lambda i,k:{"mc":0})
        self.assertEqual(r["rows"]["1:tt0000001"]["ratings"],{"rt":88,"mc":0})
    def test_stop(self):
        def stop(*args): raise StopProvider()
        r=update([feed(film(1),film(2))],{},"fake",TODAY,stop)
        self.assertEqual(r["state"],"blocked-or-limited")
        self.assertEqual(r["attempted"],1)
        self.assertEqual(update([feed(film(1))],r,"fake",TODAY+dt.timedelta(days=1),stop),r)
    @patch("fill_ratings.fetch_json")
    def test_lookup(self,fetch):
        fetch.return_value={"Response":"True","imdbID":"tt1234567","Type":"movie","Ratings":[{"Source":"Rotten Tomatoes","Value":"0%"}],"Metascore":"89"}
        self.assertEqual(lookup("tt1234567","fake"),{"rt":0,"mc":89})
        fetch.return_value["Type"]="series"
        with self.assertRaises(ValueError): lookup("tt1234567","fake")
        fetch.return_value={"Response":"False","Error":"Request limit reached!"}
        with self.assertRaises(StopProvider): lookup("tt1234567","fake")

    def test_diagnostics_and_retry(self):
        def bad(i,k): raise ValueError("identity-type-missing")
        r=update([feed(film(1))],{},"fake",TODAY,bad)
        self.assertEqual(r["errors"],{"identity-type-missing":1})
        self.assertEqual(r["failed"],{"1:tt0000001":TODAY.isoformat()})
        later=update([feed(film(1))],r,"fake",TODAY+dt.timedelta(days=1),bad)
        self.assertEqual(later["attempted"],0)
        after=update([feed(film(1))],later,"fake",TODAY+dt.timedelta(days=3),lambda i,k:{"rt":80})
        self.assertEqual(after["rated"],1)
        self.assertEqual(after["failed"],{})


    @patch("fill_ratings.fetch_json")
    def test_exact_data_error_and_boolean(self,fetch):
        fetch.return_value={"Response":"False","Error":"Error getting data."}
        with self.assertRaisesRegex(ValueError,"^provider-data-error$"):
            lookup("tt1234567","fake")
        fetch.return_value={"Response":True,"imdbID":"tt1234567","Type":"movie","Ratings":None,"Metascore":"75"}
        self.assertEqual(lookup("tt1234567","fake"),{"mc":75})
        fetch.return_value={"Response":False,"error":"Quota exceeded"}
        with self.assertRaises(StopProvider):
            lookup("tt1234567","fake")

    def test_data_error_waits_without_losing_ratings(self):
        def bad(i,k): raise ValueError("provider-data-error")
        identity="1:tt0000001"
        old={"rows":{identity:{"checked":"2026-10-01","ratings":{"rt":88},"dates":{"rt":"2026-10-01"}}}}
        r=update([feed(film(1))],old,"fake",TODAY,bad)
        self.assertEqual(r["errors"],{"provider-data-error":1})
        self.assertEqual(r["failure_kinds"],{identity:"provider-data-error"})
        self.assertEqual(r["rows"],old["rows"])
        r=update([feed(film(1))],r,"fake",TODAY+dt.timedelta(days=3),bad)
        self.assertEqual(r["attempted"],0)
        r=update([feed(film(1))],r,"fake",TODAY+dt.timedelta(days=13),bad)
        self.assertEqual(r["attempted"],0)
        r=update([feed(film(1))],r,"fake",TODAY+dt.timedelta(days=14),lambda i,k:{"mc":75})
        self.assertEqual(r["rated"],1)
        self.assertEqual(r["failed"],{})
        self.assertEqual(r["failure_kinds"],{})
        self.assertEqual(r["rows"][identity]["ratings"],{"rt":88,"mc":75})
