import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from services import paper_service, radar_store, workflow


class ExplicitCollectionTests(unittest.TestCase):
    def test_legacy_items_remain_available_without_counting_as_selected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"
            paper = dict(arxiv_id="1",version=1,title="Old",authors="",summary="",published="",
                         updated="",categories="",url="",pdf_url="")
            paper_service.save_papers([paper], path)
            self.assertEqual(len(paper_service.list_papers(path)), 1)
            self.assertEqual(paper_service.list_explicit_papers(path), [])
            paper_service.save_papers([paper], path, explicit=True)
            self.assertEqual(len(paper_service.list_explicit_papers(path)), 1)

    def test_daily_refresh_claimed_once_and_report_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"
            rows = [dict(url=f"https://example.org/{i}", source="ieee", title=f"Robot {i}",
                         summary="", published="2026-12-10T10:00:00+00:00", category="其他",
                         provenance="test", external_id=str(i)) for i in range(40)]
            radar_store.save_news(rows, path)
            report = workflow.report(1, datetime(2026,12,10,12,tzinfo=timezone.utc), path)
            self.assertEqual(sum(line.startswith("- ") for line in report.splitlines()), 30)
            with patch("services.workflow.collect", return_value=[("test", "成功", 1, "")]), \
                 patch("services.workflow.threading.Thread") as thread:
                self.assertTrue(workflow.refresh_daily(path, "2026-12-10"))
                self.assertFalse(workflow.refresh_daily(path, "2026-12-10"))
                thread.assert_called_once()


if __name__ == "__main__":
    unittest.main()
