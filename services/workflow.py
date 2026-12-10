"""On-demand collection and date-bounded research reports."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import argparse
import os
import sqlite3
import time
import uuid
import threading
from urllib.parse import urlsplit
from collectors import arxiv_collector, openalex_collector, github_collector, rss_collector
from services import paper_service, radar_store, research_records

def refresh_daily(path, day=None):
    """Start at most one daily collection for this database, without blocking the UI."""
    day = day or datetime.now().astimezone().date().isoformat()
    with radar_store.connect(path) as conn:
        claimed = conn.execute("INSERT OR IGNORE INTO daily_news_refresh VALUES (?, 'running')", (day,)).rowcount
    if not claimed:
        return False
    def run():
        try:
            results = collect(news_only=True, path=path)
            ok = any(status == "成功" for _, status, _, _ in results)
        except Exception:
            ok = False
        with radar_store.connect(path) as conn:
            conn.execute("UPDATE daily_news_refresh SET status=? WHERE day=?", ("success" if ok else "failed", day))
    threading.Thread(target=run, daemon=True, name="ai4robot-daily-news").start()
    return True

def rank_news(rows):
    """Rank by robot relevance, source type and date; sources do not supply view counts."""
    sources = {source["id"]: source for source in rss_collector.sources()}
    priority = {"高校与科研": 2, "政府与政策": 2, "企业与行业": 1}
    def key(row):
        try:
            published = datetime.fromisoformat(row.get("published") or "")
            stamp = published.replace(tzinfo=published.tzinfo or timezone.utc).timestamp()
        except (ValueError, TypeError, OverflowError):
            stamp = 0
        return (int(stamp // (7 * 86400)),
                row.get("category") not in ("其他", "other", ""),
                priority.get(sources.get(row.get("source"), {}).get("kind"), 0), stamp)
    return sorted(rows, key=key, reverse=True)

@contextmanager
def lease(path=None):
    owner = uuid.uuid4().hex
    with radar_store.connect(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        now = time.time()
        conn.execute("DELETE FROM workflow_lock WHERE expires < ?", (now,))
        try:
            conn.execute("INSERT INTO workflow_lock VALUES(1,?,?)", (owner, now + 1800))
        except sqlite3.IntegrityError as error:
            raise RuntimeError("已有采集任务，稍后再试") from error
    try:
        yield
    finally:
        with radar_store.connect(path) as conn:
            conn.execute("DELETE FROM workflow_lock WHERE owner=?", (owner,))

def collect(query="robot manipulation", *, news_only=False, path=None):
    if not news_only and not query.strip():
        raise ValueError("请输入公开检索词")
    jobs = []
    if not news_only:
        jobs.extend([
            ("arXiv", lambda: arxiv_collector.fetch(query, limit=20, retries=1, timeout=10), paper_service.save_papers),
            ("OpenAlex", lambda: openalex_collector.fetch(query, limit=20, timeout=10), paper_service.save_papers),
            ("GitHub", lambda: github_collector.fetch(query, limit=15, timeout=10), radar_store.save_repos),
        ])
    jobs.extend((source["name"],lambda source=source: rss_collector.fetch(source),radar_store.save_news)
                for source in rss_collector.sources() if source["enabled"])
    results = []
    with lease(path):
        for source, fetch, save in jobs:
            try:
                rows = fetch()
                save(rows, path)
                result = (source, "成功", len(rows), "")
            except Exception as error:
                # Remote URLs and request credentials do not belong in persistent logs.
                code = getattr(error, "code", None)
                detail = f"HTTP {code}" if isinstance(code, int) else type(error).__name__
                result = (source, "失败", 0, detail)
            radar_store.log(*result, path=path)
            results.append(result)
    return results

def _dated(value, first, last):
    try:
        dt = datetime.fromisoformat(value)
        return first <= (dt.astimezone(first.tzinfo) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)) < last
    except (ValueError, TypeError):
        return False

def report(days=1, now=None, path=None):
    if days not in (1, 7):
        raise ValueError("仅支持日报和七日周报")
    now = now or datetime.now().astimezone()
    last = now
    first = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    report_lines = [f"# 科研{'日报' if days == 1 else '周报'} · {now.date()}", "",
                    f"统计范围 {first.isoformat(timespec='minutes')} 至 {last.isoformat(timespec='minutes')}。"]
    groups = (
        ("论文（发布日期）",paper_service.list_explicit_papers(path),"published","title","url"),
        ("开源项目（首次采集）",radar_store.explicit_repos(path),"collected","name","url"),
        ("机器人资讯（发布日期）",rank_news(radar_store.news(path)),"published","title","url"),
        ("复现与实验进度（最后修改）",
         [r for r in research_records.list_records(path=path) if r["kind"] in ("experiment","reproduction")],
         "updated_at","title",None),
    )
    papers = {p["arxiv_id"]: p["url"] for p in groups[0][1]}
    remaining = 30
    for title, entries, timestamp, label, link in groups:
        report_lines += ["", "## " + title]
        matched = [r for r in entries if _dated(r.get(timestamp),first,last)][:remaining]
        remaining -= len(matched)
        if not matched:
            report_lines.append("此时间段暂无记录。")
        for row in matched:
            name = " ".join(row[label].split())
            url = row.get(link, "") if link else papers.get(row.get("paper_id"), "")
            suffix = f" — <{url}>" if url and urlsplit(url).scheme in ("http","https") else ""
            report_lines.append(f"- {name}{suffix}")
    todo = [r for r in paper_service.list_explicit_papers(path) if r["favorite"] and r["reading_status"] != "已读"][:remaining]
    report_lines += ["", "## 待办线索"]
    report_lines.extend(f"- 待读收藏 · {' '.join(row['title'].split())}" for row in todo[:10])
    if not todo:
        report_lines.append("暂无未读收藏。")
    return "\n".join(report_lines) + "\n"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--query", default="robot manipulation")
    parser.add_argument("--days", type=int, choices=(1,7), default=1)
    args = parser.parse_args()
    if args.refresh:
        if os.environ.get("AI4ROBOT_SCHEDULE_ENABLED") != "1":
            parser.error("启用外部调度前请设置 AI4ROBOT_SCHEDULE_ENABLED=1")
        import sys
        for result in collect(args.query):
            print(*result, file=sys.stderr)
    print(report(args.days), end="")

if __name__ == "__main__":
    main()
