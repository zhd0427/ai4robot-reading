import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from collectors.openalex_collector import parse_results, fetch
from services.paper_service import save_papers,list_papers,update_state

ITEM={"id":"https://openalex.org/W123", "display_name":"Robot Paper", "doi":"https://doi.org/10.1234/example", "publication_date":"2025-02-03", "type":"article", "authorships":[{"author":{"display_name":"A"}}], "abstract_inverted_index":{"world":[1],"Hello":[0]}, "best_oa_location":None}
class OpenAlexTests(unittest.TestCase):
    def test_metadata_and_persistence(self):
        rows=parse_results({"results":[ITEM]}); self.assertEqual(rows[0]['summary'],'Hello world'); self.assertEqual(rows[0]['pdf_url'],''); self.assertEqual(rows[0]['url'],ITEM['doi'])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.db'; save_papers(rows,path); update_state('openalex:W123',True,'已读','笔记',path); save_papers(rows,path)
            result=list_papers(path); self.assertEqual(len(result),1); self.assertEqual(result[0]['notes'],'笔记')
    def test_rate_limit_secret_redacted(self):
        with patch('collectors.openalex_collector.urllib.request.urlopen',side_effect=HTTPError('https://api.openalex.org/?api_key=SECRET',429,'limit',None,None)):
            with self.assertRaises(RuntimeError) as e: fetch('robot')
            self.assertNotIn('SECRET',str(e.exception)); self.assertIn('429',str(e.exception))
    def test_invalid_envelope(self):
        with self.assertRaises(ValueError): parse_results({"error":"no"})
