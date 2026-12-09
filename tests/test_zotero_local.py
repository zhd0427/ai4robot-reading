import io, json, unittest
from unittest.mock import patch
from services.zotero_local import search
class ZoteroTests(unittest.TestCase):
    def test_read_only_results(self):
        payload=[{'key':'AB12CD34','data':{'itemType':'journalArticle','title':'Robot paper','DOI':'10.1/test','creators':[{'firstName':'A','lastName':'B'}]}},{'key':'EF12GH34','data':{'itemType':'attachment'}}]
        with patch('services.zotero_local.urlopen',return_value=io.BytesIO(json.dumps(payload).encode())) as request:
            rows=search('robot'); self.assertEqual(len(rows),1); self.assertEqual(rows[0]['url'],'zotero://select/library/items/AB12CD34'); self.assertEqual(request.call_args.args[0].get_method(),'GET')
    def test_offline(self):
        with patch('services.zotero_local.urlopen',side_effect=OSError('offline')):
            with self.assertRaises(RuntimeError): search('robot')
    def test_empty_query(self):
        with self.assertRaises(ValueError): search(' ')

    def test_notes_and_annotations_read_from_selected_item(self):
        from services.zotero_local import annotations
        parent = [{'data':{'itemType':'note','note':'<p>Read this</p>'}},
                  {'key':'PDF12345','data':{'itemType':'attachment','contentType':'application/pdf'}}]
        child = [{'data':{'itemType':'annotation','annotationText':'Key sentence','annotationPageLabel':'5'}}]
        replies = [io.BytesIO(json.dumps(value).encode()) for value in (parent,child)]
        with patch('services.zotero_local.urlopen',side_effect=replies) as opener:
            rows = annotations('ITEM1234',server_id='fixture')
        self.assertEqual(rows[0]['text'],'Read this')
        self.assertEqual(rows[1]['page'],'5')
        self.assertTrue(all(call.args[0].get_method() == 'GET' for call in opener.call_args_list))
