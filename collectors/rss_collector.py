"""Import metadata from configured public RSS and Atom feeds."""
import json
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen
from xml.etree import ElementTree

from collectors.news_index import parse_index

MAX_BYTES = 3_000_000
ATOM = "{http://www.w3.org/2005/Atom}"
RULES = {
    "人形机器人": ("humanoid", "biped", "人形机器人", "双足机器人"),
    "VLA / 基础模型": ("foundation model", "vision-language-action", "physical ai", "具身智能", "视觉语言动作"),
    "灵巧手": ("dexterous", "robotic hand", "gripper", "灵巧手"),
    "农业机器人": ("agriculture", "harvest", "farming", "农业机器人", "采摘机器人"),
    "商业化": ("commercial", "funding", "deployment", "acquisition", "融资", "量产", "商业化"),
}
ROBOT_TERMS = ("机器人", "具身智能", "机械臂", "灵巧手", "机器狗", "自主移动机器人", "robotics")
ROBOT_WORDS = re.compile(r"\b(?:robots?|robotic|cobots?|humanoids?)\b")

def sources():
    return json.loads((Path(__file__).resolve().parents[1] / "config/news_sources.json").read_text(encoding="utf-8"))

def canonical(url):
    try:
        ref = urlsplit(url.strip())
        if ref.scheme not in ("http", "https") or not ref.hostname or ref.username or ref.password:
            return ""
    except ValueError:
        return ""
    pairs = [(k,v) for k,v in parse_qsl(ref.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}]
    return urlunsplit((ref.scheme, ref.netloc.lower(), ref.path or "/", urlencode(sorted(pairs)), ""))

class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

def date(value, default_tz=timezone.utc):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            stamp = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return ""
    return stamp.replace(tzinfo=stamp.tzinfo or default_tz).astimezone(default_tz).isoformat()


def _news_row(link, title, summary, published, source, external_id=""):
    url = canonical(link)
    if not url or not title:
        return None
    searchable = (title + " " + summary).casefold()
    if source.get("robot_only") and not (any(term in searchable for term in ROBOT_TERMS)
                                         or ROBOT_WORDS.search(searchable)):
        return None
    category = next((name for name, terms in RULES.items() if any(t in searchable for t in terms)), "其他")
    return dict(url=url, source=source["id"], title=title, summary=summary, category=category,
                provenance=source["provenance"], published=published, external_id=external_id or url)

def parse(data, source):
    if len(data) > MAX_BYTES or b"<!doctype" in data.lower() or b"<!entity" in data.lower():
        raise ValueError("拒绝过大或含 DTD 的 feed")
    root = ElementTree.fromstring(data)
    if root.tag == "rss":
        entries, prefix = root.findall("./channel/item"), ""
    elif root.tag == ATOM + "feed":
        entries, prefix = root.findall(ATOM + "entry"), ATOM
    else:
        raise ValueError("未知 feed 格式")
    rows = []
    clock = timezone(timedelta(hours=8)) if source.get("region") == "国内" else timezone.utc
    for entry in entries[:100]:
        def value(*names):
            return next((v.strip() for name in names if (v := entry.findtext(prefix + name))), "")
        link = value("link")
        if prefix:
            link = next((el.get("href", "") for el in entry.findall(prefix + "link")
                         if el.get("rel", "alternate") == "alternate"), "")
        summary = Text()
        summary.feed(value("description", "summary")[:16000])
        plain = " ".join(" ".join(summary.parts).split())[:800]
        published = date(value("pubDate", "published", "updated"), clock)
        if row := _news_row(link, value("title"), plain, published, source, value("guid", "id")):
            rows.append(row)
    return rows


class _SameIndexHost(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        current, target = urlsplit(req.full_url), urlsplit(newurl)
        if target.scheme != "https" or target.netloc != current.netloc:
            raise ValueError("新闻栏目跳转到其他来源")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(source, timeout=8):
    req = Request(source["url"], headers={"User-Agent": "AI4Robot/1.0 RSS reader"})
    if not source.get("index"):
        with urlopen(req, timeout=timeout) as response:
            return parse(response.read(MAX_BYTES + 1), source)
    with build_opener(_SameIndexHost()).open(req, timeout=timeout) as response:
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("新闻栏目超过大小上限")
        listing = data.decode(response.headers.get_content_charset() or "utf-8")
        articles = parse_index(listing, response.geturl(), source["index"])
    return [row for link, title, published in articles if (row := _news_row(link,title,"",published,source))]
