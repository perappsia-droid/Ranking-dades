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
