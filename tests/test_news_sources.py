import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from collectors import news_index, rss_collector
from services import radar_store


class NewsSourceTests(unittest.TestCase):
    def test_official_index_profiles_preserve_article_dates(self):
        cases = [
            ("miit", "https://www.miit.gov.cn/RRSdy/index.html",
             '<li><a href="/gzcy/yjzj/art/2026/art_ab12.html" title="机器人标准征求意见">机器人标准</a><span>12-02</span></li>',
             "机器人标准征求意见", "2026-12-02"),
            ("beijing", "https://jxj.beijing.gov.cn/hyjj/xzscl/",
             '<li><a href="./202611/t20261113_1234.html">具身智能机器人政策</a><span class="date">[2026-11-13]</span></li>',
             "具身智能机器人政策", "2026-11-13"),
            ("sjtu", "https://robotics.sjtu.edu.cn/xyxw.html",
             '<li><a href="/xyxw/1209.html"><div class="time"><p>08-01</p><span>2026</span></div>'
             '<div class="txt line-2">自动导航研究</div></a></li>',
             "自动导航研究", "2026-08-01"),
            ("sia", "https://sia.cas.cn/xwzx/kydt/",
             '<li><a href="./202611/t20261117_1234.html">机器人科研动态</a><span class="right">2026-11-17</span></li>',
             "机器人科研动态", "2026-11-17"),
            ("unitree", "https://www.unitree.com/cn/news/",
             '<li><a href="/cn/news/53"><img alt="海报"><p class="title">机器人动态</p><p class="date">2026-12-09</p></a></li>',
             "机器人动态", "2026-12-09"),
        ]
        for profile, url, html, title, day in cases:
            with self.subTest(profile=profile):
                (row,) = news_index.parse_index(html, url, profile)
                self.assertEqual((row[1], row[2]), (title, day+"T00:00:00+08:00"))

    def test_index_does_not_accept_offsite_articles(self):
        html = '<li><a href="https://example.net/cn/news/53"><p class="title">标题</p></a></li>'
        with self.assertRaises(ValueError):
            news_index.parse_index(html, "https://www.unitree.com/cn/news/", "unitree")

    def test_robot_only_filter_applies_to_general_sources(self):
        source = {"id":"policy", "provenance":"official", "region":"国内", "robot_only":True}
        feed = ("<rss><channel><item><title>人形机器人标准征求意见</title>"
                "<link>https://example.org/robot</link><pubDate>2026-12-02 00:00:00</pubDate></item>"
                "<item><title>一般财务政策</title><link>https://example.org/finance</link></item></channel></rss>")
        (row,) = rss_collector.parse(feed.encode(), source)
        self.assertEqual(row["category"], "人形机器人")
        self.assertEqual(row["published"], "2026-12-02T00:00:00+08:00")

    def test_region_and_kind_filter_existing_articles(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {
            "AI4ROBOT_DATA_ROOT": root, "AI4ROBOT_RUNTIME": "local", "AI4ROBOT_LLM_ENABLED": "0",
        }):
            def entry(source):
                return dict(url="https://example.org/"+source, source=source, title=source, summary="",
                            published="2026-12-02T00:00:00+08:00", category="其他",
                            provenance="fixture", external_id=source)

            domestic = ("miit-cn", "sjtu-robotics", "unitree-cn")
            radar_store.save_news([entry(source) for source in (*domestic,"ieee")])
            app = AppTest.from_file("app.py").run()
            app.sidebar.radio[0].set_value("产业新闻").run()
            next(field for field in app.selectbox if field.label=="来源地区").set_value("国内").run()
            next(field for field in app.selectbox if field.label=="来源类型").set_value("高校与科研").run()
            self.assertFalse(app.exception)
            favorites = [b.key for b in app.button if b.key and b.key.startswith("news-fav-")]
            self.assertEqual(favorites, ["news-fav-https://example.org/sjtu-robotics"])
