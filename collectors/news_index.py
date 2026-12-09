"""Collect only the article metadata shown in supported public news listings."""
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit


INDEXES = {
    "miit": (r"/(?:gzcy|xwfb|zwgk|jgsj)(?:/[\w-]+)+/art/20\d{2}/art_[\da-f]+\.html", "", ""),
    "unitree": (r"/cn/news/\d+/?", "title", "date"),
    "beijing": (r"/hyjj/xzscl/\d{6}/t\d{8}_\d+\.html", "", "date"),
    "sia": (r"/xwzx/kydt/\d{6}/t\d{8}_\d+\.html", "", "right"),
    "sjtu": (r"/xyxw/\d+\.html", "txt", "time"),
}
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
LOCAL_TIME = timezone(timedelta(hours=8))


@dataclass
class Element:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)

    def nodes(self):
        stack = [self]
        while stack:
            node = stack.pop()
            yield node
            stack.extend(child for child in reversed(node.children) if isinstance(child, Element))

    def text(self):
        stack, parts = [self], []
        while stack:
            item = stack.pop()
            if isinstance(item, str):
                parts.append(item)
            elif item.tag not in ("script", "style"):
                stack.extend(reversed(item.children))
        return " ".join(" ".join(parts).split())

    def class_text(self, name):
        for node in self.nodes():
            if name in (node.attrs.get("class") or "").split():
                return node.text()
        return ""


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = Element("document")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Element(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.stack[-1].tag not in ("script", "style"):
            self.stack[-1].children.append(data)


def published(value):
    standard = re.search(r"(20\d{2})-(\d{1,2})-(\d{1,2})", value)
    reordered = re.search(r"(\d{1,2})-(\d{1,2})\s+(20\d{2})", value) if not standard else None
    if standard:
        parts = standard.groups()
    elif reordered:
        month, day, year = reordered.groups()
        parts = year, month, day
    else:
        return ""
    try:
        day = date(*map(int, parts))
    except ValueError:
        return ""
    return datetime.combine(day, time.min, LOCAL_TIME).isoformat()


def parse_index(document, url, profile):
    article_path, title_class, date_class = INDEXES[profile]
    base = urlsplit(url)
    parser = Document()
    parser.feed(document)
    parser.close()
    found = {}
    for item in parser.root.nodes():
        if item.tag != "li":
            continue
        for anchor in item.nodes():
            if anchor.tag != "a" or not anchor.attrs.get("href"):
                continue
            try:
                link = urljoin(url, anchor.attrs["href"])
                parts = urlsplit(link)
            except ValueError:
                continue
            if parts.scheme != "https" or parts.netloc != base.netloc or not re.fullmatch(article_path, parts.path):
                continue
            title = anchor.class_text(title_class) if title_class else anchor.attrs.get("title") or anchor.text()
            title = " ".join(title.split())
            if title:
                date_text = item.class_text(date_class) if date_class else ""
                if profile == "miit":
                    # This official list displays MM-DD and puts the year in the article path.
                    year = parts.path.split("/")[-2]
                    short = next((node.text() for node in item.nodes()
                                  if node.tag == "span" and re.fullmatch(r"\d{2}-\d{2}", node.text())), "")
                    date_text = f"{year}-{short}" if short else ""
                found.setdefault(link, (link, title, published(date_text)))
            break
    if not found:
        raise ValueError("新闻栏目未识别出文章，可能需要更新解析规则")
    return list(found.values())[:100]
