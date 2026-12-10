"""Portable JSON backup of data only; never executes uploaded SQL."""
import json
import sqlite3
from contextlib import closing
from services import paper_service

TABLES = ("resources", "papers", "paper_identifiers", "repositories", "news_items",
          "news_ids", "research_records", "record_details", "zotero_links",
          "content_summaries", "collection_runs")
MAX_BYTES = 20 * 1024 * 1024

def export_data(path=None):
    path = paper_service.migrate(path)
    with closing(sqlite3.connect(path)) as conn:
        conn.row_factory = sqlite3.Row
        tables = {table: [dict(row) for row in conn.execute(f'SELECT * FROM "{table}"')]
                  for table in TABLES}
    return json.dumps({"format": "ai4robot-workspace", "version": 1, "tables": tables},
                      ensure_ascii=False).encode("utf-8")

def import_data(raw, path=None):
    if len(raw) > MAX_BYTES:
        raise ValueError("备份超过 20 MiB")
    try:
        doc = json.loads(raw)
        if (not isinstance(doc, dict) or doc.get("format") != "ai4robot-workspace"
                or doc.get("version") != 1 or not isinstance(doc.get("tables"), dict)
                or not set(doc["tables"]) <= set(TABLES)):
            raise ValueError
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise ValueError("请选择本工作台导出的有效 JSON 备份") from None
    path = paper_service.migrate(path)
    with closing(sqlite3.connect(path)) as conn:
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                if any(conn.execute(f'SELECT 1 FROM "{table}" LIMIT 1').fetchone()
                       for table in TABLES):
                    raise ValueError("当前工作区已有数据，请先备份；只允许向空工作区恢复")
                for table in TABLES:
                    columns = [row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')]
                    rows = doc["tables"].get(table, [])
                    if not isinstance(rows, list) or len(rows) > 20000:
                        raise ValueError("备份中的记录数量或格式无效")
                    for row in rows:
                        if (not isinstance(row, dict) or set(row) != set(columns)
                                or any(value is not None and type(value) not in (str, int, float)
                                       for value in row.values())):
                            raise ValueError("备份字段与当前版本不兼容")
                        conn.execute(f'INSERT INTO "{table}" VALUES ({",".join("?" for _ in columns)})',
                                     [row[column] for column in columns])
                problems = conn.execute("PRAGMA foreign_key_check").fetchall()
                if problems:
                    raise ValueError("备份中的关联记录不完整")
        except (sqlite3.Error, OverflowError):
            raise ValueError("备份数据无效，恢复已回滚") from None
