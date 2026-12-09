import io,json,unittest
from unittest.mock import patch
from collectors.github_collector import fetch
class GithubTests(unittest.TestCase):
 def test_parse_public(self):
  data={'items':[{'id':123,'full_name':'a/b','html_url':'https://github.com/a/b','license':None}]}
  with patch('collectors.github_collector.urllib.request.urlopen',return_value=io.BytesIO(json.dumps(data).encode())):
   x=fetch('robot'); self.assertEqual(x[0]['license'],'未知'); self.assertEqual(x[0]['id'],'123')
 def test_network_failure(self):
  with patch('collectors.github_collector.urllib.request.urlopen',side_effect=OSError('offline')):
   with self.assertRaises(RuntimeError): fetch('robot')
