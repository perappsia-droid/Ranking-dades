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
  self.assertEqual({k:metadata("tv",d)[k] for k in ("year","end","seasons")},{"year":1997,"end":None,"seasons":{"1":1997,"2":1998}})
  d["status"]="Ended"
  self.assertEqual(metadata("tv",d)["end"],2026)
 def test_invalid(self):
  from posters import original_year
  for x in [None,"","2026-02-30","1900","xxx","2200-01-01"]:
   self.assertIsNone(original_year(x))

class QualityTests(unittest.TestCase):
 def test_metadata(self):
  from posters import metadata
  from datetime import date
  m=metadata('movie',{'release_date':'2025-01-02','adult':False,'original_language':'en','genres':[{'id':99,'name':'Documental'}], 'watch/providers':{'results':{'ES':{'flatrate':[{'provider_name':'Netflix'}],'rent':[{'provider_name':'Apple TV'}]},'US':{'flatrate':[{'provider_name':'HBO Max'}]}}}})
  self.assertEqual(m['genreIds'],[99])
  self.assertEqual(m['genreNames'],['Documental'])
  self.assertEqual(m['esSubscriptionProviders'],['Netflix'])
  self.assertEqual(m['providersChecked'],date.today().isoformat())
  self.assertFalse(m['adult'])
 def test_provider_unknown(self):
  from posters import metadata,merge_metadata
  m=metadata('movie',{})
  self.assertNotIn('providersChecked',m)
  self.assertEqual(merge_metadata({'year':1982,'providersChecked':'2026-12-01','esSubscriptionProviders':['Netflix']},m)['esSubscriptionProviders'],['Netflix'])
  self.assertEqual(merge_metadata({'year':1982},m)['year'],1982)
  self.assertEqual(metadata('movie',{'watch/providers':{'results':{'US':{'flatrate':[]}}}})['esSubscriptionProviders'],[])
 def test_bounded_rotation(self):
  from posters import select_needed, metadata_due,LIMIT
  from datetime import date
  today=date(2026,12,28)
  meta={'qualityVersion':1,'providersChecked':'2026-12-28','metadataChecked':'2026-12-28','year':2020,'seasons':{}}
  self.assertFalse(metadata_due(meta,today))
  self.assertTrue(metadata_due({'qualityVersion':1,'providersChecked':'2026-12-20'},today))
  self.assertEqual(select_needed(['tv:1','tv:2'],{'tv:1':meta},{'tv:1':'/a.jpg'}, {},today),['tv:2'])
  self.assertEqual(len(select_needed([f'tv:{n}' for n in range(1,400)],{}, {},{},today)),LIMIT)

class DetailsTests(unittest.TestCase):
 def test_bounded_metadata_and_preservation(self):
  from posters import metadata,merge_metadata
  m=metadata('tv',{'overview':'A '*300,'credits':{'cast':[{'name':x} for x in ['A','B','A','C','D']]}})
  self.assertEqual(m['cast'],['A','B','C'])
  self.assertLessEqual(len(m['overview']),500)
  self.assertEqual(merge_metadata(m,metadata('tv',{}))['cast'],['A','B','C'])
  self.assertEqual(merge_metadata(m,metadata('tv',{}))['overview'],m['overview'])

class CountryTest(unittest.TestCase):
 def test_first_origin(self):
  from posters import metadata
  self.assertEqual(metadata('tv',{'origin_country':['US','ES'],'production_countries':[{'iso_3166_1':'ES'}]})['primaryCountry'],'US')
 def test_first_production(self):
  from posters import metadata
  self.assertEqual(metadata('movie',{'production_countries':[{'iso_3166_1':'FR'},{'iso_3166_1':'ES'}]})['primaryCountry'],'FR')
 def test_missing_preserved(self):
  from posters import metadata,merge_metadata
  self.assertNotIn('primaryCountry',metadata('movie',{}))
  self.assertEqual(merge_metadata({'primaryCountry':'GB'},metadata('movie',{}))['primaryCountry'],'GB')
