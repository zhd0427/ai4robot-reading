"""Optional structured fields for existing research records."""
import json
from services.radar_store import connect

STAGES = ("候选","环境","官方 demo","基线训练","评测","自有数据","仿真 / 只读影子","授权实机记录","报告")
MODES = ("离线","模拟","只读状态","影子推理","实际试验记录")

def load(ident, path=None):
    with connect(path) as conn:
        row = conn.execute("SELECT payload FROM record_details WHERE id=?", (ident,)).fetchone()
        return json.loads(row[0]) if row else {}

def write(conn, ident, data):
    if data is not None:
        conn.execute("""INSERT INTO record_details(id,payload) VALUES(?,?)
            ON CONFLICT(id) DO UPDATE SET payload=excluded.payload""",
            (ident,json.dumps(data,ensure_ascii=False)))

def link_zotero(paper_id, key, path=None):
    if not (key.isascii() and key.isalnum() and 1 <= len(key) <= 32):
        raise ValueError("无效 Zotero 条目 ID")
    with connect(path) as conn:
        conn.execute("""INSERT INTO zotero_links(paper_id,item_key) VALUES(?,?)
            ON CONFLICT(paper_id) DO UPDATE SET item_key=excluded.item_key""", (paper_id,key))

def zotero_links(path=None):
    with connect(path) as conn:
        return dict(conn.execute("SELECT paper_id,item_key FROM zotero_links").fetchall())

def import_markdown(data):
    if len(data) > 1_000_000:
        raise ValueError("Markdown 文件上限 1 MiB")
    body = data.decode("utf-8-sig")
    title = next((line[2:].strip() for line in body.splitlines() if line.startswith("# ")), "导入的 Markdown 笔记")
    return title or "导入的 Markdown 笔记", body
