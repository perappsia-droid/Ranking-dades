import datetime
import unittest
from unittest.mock import patch
import fetch_tmdb as t
import build as b

class ExtraTests(unittest.TestCase):
    @patch("fetch_tmdb.fetch_json")
    def test_dynamic_provider_ids(self, fetch):
        fetch.return_value = {"results": [
            {"provider_name":"HBO Max","provider_id":101},
            {"provider_name":"Apple TV+","provider_id":102},
            {"provider_name":"Apple TV Store","provider_id":103},
            {"provider_name":"SkyShowtime","provider_id":104},
            {"provider_name":"Filmin","provider_id":105}
        ]}
        self.assertEqual(t.provider_ids("movie"), {"HBO Max":"101","Apple TV+":"102","SkyShowtime":"104"})
        fetch.assert_called_once_with("/watch/providers/movie", {"watch_region":"ES"})
    def test_filter(self):
        self.assertFalse(t.eligible({"genre_ids":[16],"original_language":"ja"},"tv"))
        self.assertFalse(t.eligible({"genre_ids":[99]},"movie"))
        self.assertFalse(t.eligible({"adult":True},"movie"))
        self.assertFalse(t.eligible({"original_language":"tr"},"tv"))
        self.assertTrue(t.eligible({"genre_ids":[16,10751],"original_language":"en"},"movie"))
    @patch("build.streaming_changes")
    @patch("build.fetch_json")
    @patch.dict("os.environ",{"STREAMING_API_KEY":"test"})
    def test_old_addition_not_premiere(self,fetch,changes):
        now=datetime.datetime.now(b.TZ).date()
        changes.return_value=([(now,"SkyShowtime","movie",120,None,None)],False)
        fetch.return_value={"title":"Old title","genres":[],"release_date":"2001-01-01"}
        snap={"semana":b.week_for(now),"series":[],"cine":[]}
        self.assertEqual(b.supplement(snap,{},[]),"ok")
        self.assertEqual(snap["cine"][0]["alta_catalogo"],now.isoformat())
        self.assertEqual(snap["cine"][0]["fecha"],"2001-01-01")
    @patch("fetch_tmdb.discover")
    @patch("fetch_tmdb.fetch_json")
    def test_es_digital_date(self, fetch, discover):
        date=t.today.isoformat()
        discover.side_effect=[[{"title":"Test","id":9,"release_date":"2001-01-01"}],[]]
        fetch.return_value={"results":[{"iso_3166_1":"ES","release_dates":[{"type":4,"release_date":date+"T00:00:00Z"}]}]}
        self.assertEqual(t.collect_movies({"HBO Max":"100"})[0]["fecha"],date)
    def test_filmin_excluded_from_streaming_api(self):
        self.assertEqual(set(b.SERVICES),{"hbo","apple","skyshowtime"})

if __name__=="__main__":unittest.main()
