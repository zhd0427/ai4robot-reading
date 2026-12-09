import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from collectors.rss_collector import parse
from nodes import ros2_snapshot, ssh_probe
from services import radar_store, workflow, reading, research_records, record_metadata
from services.backup import copy_database

SOURCE = dict(id="fixture",name="Fixture",provenance="测试",enabled=True)
FEED = b'<rss><channel><item><guid>one</guid><title>Humanoid test</title><link>https://example.org/news?utm_source=x</link><pubDate>Tue, 08 Dec 2026 10:10:00 GMT</pubDate></item></channel></rss>'

class WorkbenchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/"test.db"

    def test_rss_refresh_keeps_favorite_and_feed_identity(self):
        rows = parse(FEED,SOURCE)
        self.assertEqual(rows[0]["category"],"人形机器人")
        radar_store.save_news(rows,self.path)
        radar_store.favorite_news("https://example.org/news",True,self.path)
        radar_store.save_news([dict(rows[0], url="https://example.org/revised")],self.path)
        self.assertEqual(len(radar_store.news(self.path)),1)
        self.assertEqual(radar_store.news(self.path)[0]["favorite"],1)
        with self.assertRaises(ValueError):
            parse(b"<html/>",SOURCE)

    def test_partial_failure_logs_and_windows(self):
        second = dict(SOURCE,id="second",name="Second")
        with patch("collectors.rss_collector.sources",return_value=[SOURCE,second]), patch(
                "collectors.rss_collector.fetch",side_effect=[ValueError("bad"),parse(FEED,second)]):
            result = workflow.collect(news_only=True,path=self.path)
        self.assertEqual([r[1] for r in result],["失败","成功"])
        self.assertEqual(len(radar_store.runs(self.path)),2)
        now = datetime(2026,12,8,12,tzinfo=timezone.utc)
        self.assertIn("Humanoid test",workflow.report(1,now,self.path))
        next_day = datetime(2026,12,9,12,tzinfo=timezone.utc)
        self.assertNotIn("Humanoid test",workflow.report(1,next_day,self.path))
        self.assertIn("Humanoid test",workflow.report(7,next_day,self.path))

    def test_distinct_workers_do_not_refresh_simultaneously(self):
        with workflow.lease(self.path):
            with self.assertRaises(RuntimeError):
                with workflow.lease(self.path):
                    self.fail("overlapping refresh")
        with workflow.lease(self.path):
            pass

    def test_restore_and_details(self):
        ident = research_records.create("reproduction","Example","body",path=self.path,details={"stage":"评测"})
        target = self.path.with_name("restored.db")
        copy_database(self.path,target)
        self.assertEqual(record_metadata.load(ident,target),{"stage":"评测"})
        research_records.delete(ident,target)
        self.assertEqual(record_metadata.load(ident,target),{})
        self.assertEqual(record_metadata.load(ident,self.path),{"stage":"评测"})
        with self.assertRaises(FileExistsError):
            copy_database(self.path,target)

    def test_pdf_selects_numbered_text_page(self):
        writer = PdfWriter()
        font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),
                                 NameObject("/BaseFont"):NameObject("/Helvetica")})
        for name in ("first","second"):
            page = writer.add_blank_page(200,200)
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F1 12 Tf 10 10 Td ({name}) Tj ET".encode())
            page[NameObject("/Contents")] = stream
            page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
        buffer = io.BytesIO()
        writer.write(buffer)
        selected = reading.pages(buffer.getvalue(),2,2)
        self.assertEqual(selected,[(2,"second")])
        self.assertIn("PDF 第 2 页",reading.prompt("Sample","",selected))

    def test_opt_in_model_and_failure(self):
        settings = {"AI4ROBOT_LLM_ENABLED":"1","AI4ROBOT_LLM_URL":"http://127.0.0.1:8000/v1/chat/completions",
                    "AI4ROBOT_LLM_MODEL":"fixture"}
        with patch.dict(os.environ,settings),patch("services.reading.build_opener") as opener:
            with self.assertRaises(ValueError):
                reading.summarize("test")
            opener.assert_not_called()
            opener.return_value.open.return_value = io.BytesIO(b'{"choices":[{"message":{"content":"test summary"}}]}')
            self.assertEqual(reading.summarize("test",consent=True),"test summary")
            opener.return_value.open.side_effect = OSError()
            with self.assertRaises(RuntimeError):
                reading.summarize("test",consent=True)

    def test_ssh_allowlist_and_robot_snapshot(self):
        with patch.dict(os.environ,{"AI4ROBOT_SSH_ENABLED":"1","AI4ROBOT_SSH_HOST":"user@fixture"}),patch("nodes.ssh_probe.shutil.which",return_value="ssh"):
            calls = []
            def runner(args,**kwargs):
                calls.append(args)
                return type("Result",(),{"stdout":"sample","returncode":0})()
            self.assertIn("已完成",ssh_probe.probe(runner)["status"])
            self.assertEqual([args[-1] for args in calls],list(ssh_probe.COMMANDS.values()))
            self.assertTrue(all("StrictHostKeyChecking=yes" in args for args in calls))
        sample = json.dumps({"schema":1,"topics":[{"name":"/joint_states","types":["sensor_msgs/msg/JointState"]}]})
        self.assertEqual(ros2_snapshot.parse_snapshot(sample)["topics"][0]["name"],"/joint_states")
        with self.assertRaises(ValueError):
            ros2_snapshot.parse_snapshot('{"schema":0}')
