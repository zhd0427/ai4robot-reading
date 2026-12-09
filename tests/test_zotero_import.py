import io
import json
import unittest
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from services import zotero_import, zotero_pdf

PAPER = dict(arxiv_id="2501.10001",title="Robot paper",authors="Ada Example, Bo Test",
             published="2025-01-03T00:00:00Z",summary="An abstract",
             url="https://arxiv.org/abs/2501.10001v3",pdf_url="https://arxiv.org/pdf/2501.10001v3")
SERVER = "local-instance"
KEY = "z"*32
UPLOAD = "t"*32
FOLDER = zotero_import.Collection("ABCD2345","机器人","我的文库 / 机器人",SERVER)
PDF = b"%PDF-1.4\nfile content\n%%EOF\n"

class Response(io.BytesIO):
    def __init__(self,doc=None,*,server=SERVER,raw=None):
        super().__init__(raw if raw is not None else (json.dumps(doc).encode() if doc is not None else b"API root"))
        self.headers = {"Zotero-Server-ID":server,"Last-Modified-Version":"10"}

class ImportTests(unittest.TestCase):
    def test_new_paper_and_actual_pdf_in_selected_collection(self):
        paths = []
        def endpoint(request,timeout):
            route = urlsplit(request.full_url)
            self.assertEqual(route.netloc,"127.0.0.1:23119")
            if route.path == "/api/":
                return Response()
            if route.path.endswith("/collections/"+FOLDER.key):
                return Response({"data":{"name":FOLDER.name}})
            if request.get_method() == "GET":
                return Response([])
            paths.append(route.path)
            if route.path.endswith("/authorize"):
                self.assertEqual(json.loads(request.data),{"appName":"AI4Robot"})
                return Response({"key":KEY,"remember":True})
            if route.path.endswith("/uploads/"+UPLOAD):
                self.assertIsNone(request.get_header("Zotero-api-key"))
                self.assertEqual(request.data,PDF)
                return Response(raw=b"file accepted")
            self.assertEqual(request.get_header("Zotero-server-id"),SERVER)
            self.assertEqual(request.get_header("Zotero-api-key"),KEY)
            if route.path.endswith("/file"):
                self.assertEqual(request.get_header("If-none-match"),"*")
                form = parse_qs(request.data.decode())
                if form.get("upload")==[UPLOAD]:
                    return Response(raw=b"")
                self.assertEqual(form["filesize"],[str(len(PDF))])
                return Response({"uploadKey":UPLOAD,"url":"http://example.org/not-used"})
            paper,attachment = json.loads(request.data)
            self.assertEqual(paper["collections"],[FOLDER.key])
            self.assertEqual(paper["itemType"],"preprint")
            self.assertEqual(attachment["parentItem"],paper["key"])
            self.assertEqual((attachment["linkMode"],attachment["contentType"]),("imported_url","application/pdf"))
            return Response({"successful":{"0":{"key":paper["key"]},"1":{"key":"PDF23456"}}})
        cache = {}
        with patch("services.zotero_local.urlopen",side_effect=endpoint),patch("services.zotero_pdf.download",return_value=PDF):
            result = zotero_import.import_paper(PAPER,FOLDER,cache)
        self.assertTrue(result.pdf_saved)
        self.assertFalse(result.existed)
        self.assertEqual(cache,{SERVER:KEY})
        self.assertEqual(paths,["/api/local/authorize","/api/users/0/items","/api/users/0/items/PDF23456/file",
                                "/api/local/uploads/"+UPLOAD,"/api/users/0/items/PDF23456/file"])

    def test_existing_title_links_to_collection_without_moving_old_collections_or_downloading_again(self):
        existing = dict(key="REF23456",version=4,itemType="preprint",url=PAPER["url"],collections=["OLD23456"])
        child = dict(key="PDF23456",itemType="attachment",contentType="application/pdf",linkMode="imported_url")
        updates = []
        def endpoint(request,timeout):
            route = urlsplit(request.full_url)
            if route.path=="/api/":
                return Response()
            if route.path.endswith("/collections/"+FOLDER.key):
                return Response({"data":{"name":FOLDER.name}})
            if route.path.endswith("/items/top"):
                return Response([{"data":existing}])
            if route.path.endswith("/items/REF23456"):
                return Response({"data":existing})
            if route.path.endswith("/children"):
                return Response([{"data":child}])
            if route.path.endswith("/file"):
                raise HTTPError(request.full_url,302,"redirect",{"Location":"file:///storage/paper.pdf"},None)
            if route.path.endswith("/authorize"):
                return Response({"key":KEY,"remember":False})
            updates.extend(json.loads(request.data))
            return Response({"successful":{"0":{"key":"REF23456"}}})
        with patch("services.zotero_local.urlopen",side_effect=endpoint),patch("services.zotero_pdf.download") as remote:
            result = zotero_import.import_paper(PAPER,FOLDER)
        remote.assert_not_called()
        self.assertEqual(updates,[{"key":"REF23456","version":4,"collections":["OLD23456",FOLDER.key]}])
        self.assertEqual((result.key,result.existed,result.pdf_saved),("REF23456",True,True))

    def test_stale_or_unselected_collection_never_writes(self):
        with patch("services.zotero_local.urlopen",return_value=Response(server="new-instance")) as api:
            with self.assertRaisesRegex(zotero_import.ImportErrorLocal,"已切换"):
                zotero_import.import_paper(PAPER,FOLDER)
            with self.assertRaisesRegex(zotero_import.ImportErrorLocal,"明确选择"):
                zotero_import.import_paper(PAPER,None)
            self.assertTrue(all(call.args[0].get_method()=="GET" for call in api.call_args_list))

    def test_download_failure_keeps_bibliography_in_selected_collection(self):
        def endpoint(request,timeout):
            route = urlsplit(request.full_url)
            if route.path=="/api/":
                return Response()
            if route.path.endswith("/collections/"+FOLDER.key):
                return Response({"data":{"name":FOLDER.name}})
            if request.get_method()=="GET":
                return Response([])
            if route.path.endswith("/authorize"):
                return Response({"key":KEY,"remember":False})
            objects = json.loads(request.data)
            self.assertEqual(len(objects),1)
            self.assertEqual(objects[0]["collections"],[FOLDER.key])
            return Response({"successful":{"0":{"key":objects[0]["key"]}}})
        with patch("services.zotero_local.urlopen",side_effect=endpoint),patch(
                "services.zotero_pdf.download",side_effect=zotero_pdf.PDFUnavailable("来源限制下载")):
            result = zotero_import.import_paper(PAPER,FOLDER)
        self.assertFalse(result.pdf_saved)
        self.assertIn("来源限制下载",result.pdf_problem)

    def test_hierarchical_collection_paths(self):
        rows = [
            {"data":{"key":"PARENT23","name":"实验","parentCollection":False}},
            {"data":{"key":"CHILD234","name":"灵巧手","parentCollection":"PARENT23"}},
            {"data":{"key":"LQCAL234","name":"灵巧手","parentCollection":False}},
        ]
        with patch("services.zotero_local.urlopen",side_effect=[Response(),Response(rows)]):
            targets = zotero_import.collections()
        self.assertEqual([x.path for x in targets],["我的文库（不加入分类）","我的文库 / 实验","我的文库 / 实验 / 灵巧手","我的文库 / 灵巧手"])
        self.assertEqual(zotero_import.collection_uri(targets[2]),"zotero://select/library/collections/CHILD234")

    def test_rejects_private_pdf_destinations_and_non_pdf(self):
        with patch("services.zotero_pdf.socket.getaddrinfo",return_value=[(2,1,6,"",("127.0.0.1",443))]):
            with self.assertRaisesRegex(zotero_pdf.PDFUnavailable,"非公开"):
                zotero_pdf._public_addresses("unsafe.example")
        with self.assertRaises(zotero_pdf.PDFUnavailable):
            zotero_pdf.download("file:///tmp/paper.pdf")
        with self.assertRaisesRegex(zotero_pdf.PDFUnavailable,"不是 PDF"):
            zotero_pdf.validate(b"<html>login required</html>")
