import unittest
from posters import targets,KEY,VALID
class PostersTest(unittest.TestCase):
 def test_dedup(self):
  f={'series':[{'tmdb_id':42,'temporada':1},{'tmdb_id':42,'temporada':2}], 'cine':[{'tmdb_id':42},{'tmdb_id':'bad'}]}
  self.assertEqual(list(dict.fromkeys(targets(f))),['tv:42','movie:42'])
 def test_path(self):
  self.assertTrue(VALID.fullmatch('/abc_42.jpg'))
  self.assertFalse(VALID.fullmatch('https://bad.example/x.jpg'))
  self.assertFalse(KEY.fullmatch('tv:1/2'))
if __name__=='__main__':unittest.main()

class OriginalYearsTest(unittest.TestCase):
 def test_original_years(self):
  from posters import metadata
  self.assertEqual(metadata("movie",{"release_date":"1982-12-17"})["year"],1982)
  d={"first_air_date":"1997-08-13","last_air_date":"2026-04-04","status":"Returning Series","seasons":[{"season_number":1,"air_date":"1997-08-13"},{"season_number":2,"air_date":"1998-04-01"}]}
  self.assertEqual(metadata("tv",d),{"year":1997,"end":None,"seasons":{"1":1997,"2":1998}})
  d["status"]="Ended"
  self.assertEqual(metadata("tv",d)["end"],2026)
 def test_invalid(self):
  from posters import original_year
  for x in [None,"","2026-02-30","1900","xxx","2200-01-01"]:
   self.assertIsNone(original_year(x))
