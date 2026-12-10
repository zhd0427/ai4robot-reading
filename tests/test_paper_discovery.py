import json
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from streamlit.testing.v1 import AppTest

from collectors import crossref_collector, openalex_collector
from services import paper_service, workspace_transfer, zotero_local


OPENALEX_WORK = {
    "id": "https://openalex.org/W1", "display_name": "Journal manipulation paper",
    "type": "article", "doi": "https://doi.org/10.1234/example", "publication_date": "2026-06-01",
    "primary_location": {"source": {"type": "journal", "display_name": "IEEE Transactions on Robotics"}},
}
CROSSREF_WORK = {
    "type": "journal-article", "DOI": "10.1234/Example", "title": ["Journal manipulation paper"],
    "author": [{"given": "A", "family": "Researcher"}], "abstract": "<jats:p>Robot &amp; arm</jats:p>",
    "published": {"date-parts": [[2026, 6, 1]]},
}


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, {"AI4ROBOT_DATA_ROOT": directory.name, "AI4ROBOT_RUNTIME": "local",
                                     "AI4ROBOT_LLM_ENABLED": "0", "OPENALEX_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_crossref_issn_paging_and_ris(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"message": {"items": [CROSSREF_WORK, dict(CROSSREF_WORK, type="posted-content")]}}
        ).encode()
        with patch("collectors.crossref_collector.urlopen", return_value=response) as request:
            (row,) = crossref_collector.fetch("T-RO", "robot manipulation", start=30)
        url = urlsplit(request.call_args.args[0].full_url)
        self.assertEqual(url.path, "/journals/1941-0468/works")
        self.assertEqual(parse_qs(url.query)["offset"], ["30"])
        self.assertEqual(parse_qs(url.query)["query.bibliographic"], ["robot manipulation"])
        self.assertIn("abstract", parse_qs(url.query)["select"][0].split(","))
        self.assertEqual(row["arxiv_id"], "crossref:10.1234/example")
        self.assertEqual(row["summary"], "Robot & arm")
        self.assertIn("JO  - IEEE Transactions on Robotics", zotero_local.ris(row))
        self.assertIn("TY  - JOUR", zotero_local.ris(row))

    def test_crossref_timeout_reports_without_retry(self):
        with patch("collectors.crossref_collector.urlopen", side_effect=TimeoutError) as request:
            with self.assertRaisesRegex(RuntimeError, "Crossref 等待响应超时"):
                crossref_collector.fetch("IJRR")
        request.assert_called_once()


    def test_openalex_journal_filter_excludes_repository_and_conference(self):
        non_journal = dict(OPENALEX_WORK, id="https://openalex.org/W2",
                           primary_location={"source": {"type": "repository"}})
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"results": [OPENALEX_WORK, non_journal]}).encode()
        with patch("collectors.openalex_collector.urllib.request.urlopen", return_value=response) as request:
            (row,) = openalex_collector.fetch("robot", journal_only=True, page=2, latest=True)
        params = parse_qs(urlsplit(request.call_args.args[0].full_url).query)
        self.assertEqual(params["page"], ["2"])
        self.assertEqual(params["filter"], ["type:article,primary_location.source.type:journal"])
        self.assertEqual(params["sort"], ["publication_date:desc"])
        self.assertEqual(row["work_type"], "journal-article")

    def test_metadata_backup_and_exact_doi_relation_preserve_notes(self):
        from pathlib import Path
        (openalex,) = openalex_collector.parse_results({"results": [OPENALEX_WORK]})
        (crossref,) = crossref_collector.parse_results({"message": {"items": [CROSSREF_WORK]}}, "T-RO")
        paper_service.save_papers([openalex, crossref, dict(openalex, arxiv_id="openalex:W2", doi="")])
        paper_service.update_state(crossref["arxiv_id"], True, "阅读中", "本地笔记")
        paper_service.save_papers([crossref])
        related = paper_service.related_papers()
        self.assertEqual([row["right_id"] for row in related[crossref["arxiv_id"]]], ["openalex:W1"])
        restored = Path(os.environ["AI4ROBOT_DATA_ROOT"]) / "restored.db"
        workspace_transfer.import_data(workspace_transfer.export_data(), restored)
        record = next(row for row in paper_service.list_papers(restored) if row["arxiv_id"] == crossref["arxiv_id"])
        self.assertEqual((record["venue"], record["work_type"], record["notes"], record["favorite"]),
                         ("IEEE Transactions on Robotics", "journal-article", "本地笔记", 1))

    def test_local_panel_partial_success_load_more_and_journal_browse(self):
        rows = openalex_collector.parse_results({"results": [
            dict(OPENALEX_WORK, id=f"https://openalex.org/W{i}", doi="") for i in range(1, 32)
        ]})
        recent = crossref_collector.parse_results({"message": {"items": [CROSSREF_WORK]}}, "T-RO")
        app = AppTest.from_file("app.py").run()
        app.sidebar.radio[0].set_value("文献阅读").run()

        def button(label):
            return next(button for button in app.button if button.label == label)

        with patch("collectors.arxiv_collector.fetch", side_effect=RuntimeError("测试超时")) as arxiv, \
             patch("collectors.openalex_collector.fetch", side_effect=[rows[:30], rows[30:]]) as openalex:
            button("手动搜索").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("测试超时" in warning.value for warning in app.warning))
            button("加载更多").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(openalex.call_args.kwargs["page"], 2)
            self.assertEqual(len(paper_service.list_papers()), 0)
            self.assertEqual(len(paper_service.list_explicit_papers()), 0)
            app.button(key="save-paper-openalex:W1").click().run()
            self.assertEqual(len(paper_service.list_papers()), 1)
            self.assertEqual(len(paper_service.list_explicit_papers()), 1)
            arxiv.assert_called_once()

        next(r for r in app.radio if r.label == "检索方式").set_value("按期刊浏览").run()
        next(box for box in app.selectbox if box.label == "期刊").set_value("T-RO")
        with patch("collectors.crossref_collector.fetch", return_value=recent) as crossref:
            button("查看期刊论文").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(crossref.call_args.args[:2], ("T-RO", ""))
            self.assertTrue(any("Crossref · 本次已获取 1 条" in item.value for item in app.caption))
            self.assertIsNotNone(app.button(key="save-paper-crossref:10.1234/example"))
