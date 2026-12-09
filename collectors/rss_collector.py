"""Import metadata from configured public RSS and Atom feeds."""
import json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

MAX_BYTES = 3_000_000
ATOM = "{http://www.w3.org/2005/Atom}"
RULES = {
    "人形机器人": ("humanoid", "biped"),
    "VLA / 基础模型": ("foundation model", "vision-language-action", "physical ai"),
    "灵巧手": ("dexterous", "robotic hand", "gripper"),
    "农业机器人": ("agriculture", "harvest", "farming"),
    "商业化": ("commercial", "funding", "deployment", "acquisition"),
}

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

def date(value):
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            stamp = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return ""
    return stamp.replace(tzinfo=stamp.tzinfo or timezone.utc).astimezone(timezone.utc).isoformat()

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
    for entry in entries[:100]:
        def value(*names):
            return next((v.strip() for name in names if (v := entry.findtext(prefix + name))), "")
        link = value("link")
        if prefix:
            link = next((el.get("href", "") for el in entry.findall(prefix + "link")
                         if el.get("rel", "alternate") == "alternate"), "")
        url, title = canonical(link), value("title")
        if not url or not title:
            continue
        summary = Text()
        summary.feed(value("description", "summary")[:16000])
        plain = " ".join(" ".join(summary.parts).split())[:800]
        searchable = (title + " " + plain).casefold()
        category = next((name for name, terms in RULES.items() if any(t in searchable for t in terms)), "其他")
        rows.append(dict(url=url, source=source["id"], title=title, summary=plain, category=category,
                         provenance=source["provenance"], published=date(value("pubDate", "published", "updated")),
                         external_id=value("guid", "id") or url))
    return rows

def fetch(source, timeout=8):
    req = Request(source["url"], headers={"User-Agent": "AI4Robot/1.0 RSS reader"})
    with urlopen(req, timeout=timeout) as response:
        return parse(response.read(MAX_BYTES + 1), source)
