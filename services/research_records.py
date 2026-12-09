"""Local research records. Content is user-authored Markdown, never executed."""
from contextlib import closing
import sqlite3
from services.paper_service import migrate
from services import record_metadata
KINDS={'understanding','note','reproduction','experiment'}

def create(kind,title,content,paper_id='',path=None,*,details=None):
    if kind not in KINDS or not title.strip(): raise ValueError('请选择类型并填写标题')
    with closing(sqlite3.connect(migrate(path),timeout=10)) as c, c:
        cur=c.execute('INSERT INTO research_records(kind,title,paper_id,content) VALUES (?,?,?,?)',(kind,title.strip(),paper_id.strip(),content))
        record_metadata.write(c,cur.lastrowid,details)
        return cur.lastrowid

def list_records(kind=None,query='',path=None):
    if kind is not None and kind not in KINDS:
        raise ValueError("未知类型")
    with closing(sqlite3.connect(migrate(path))) as conn:
        conn.row_factory = sqlite3.Row
        terms = query.casefold().split()
        has_index = conn.execute("SELECT 1 FROM sqlite_master WHERE name='record_search'").fetchone()
        indexed = [term for term in terms if len(term)>=3 and term.isascii() and term.isalnum()]
        extra = ""
        values = [kind]
        if has_index and indexed:
            # Trigram matches handle substrings. Keep rows with custom fields for the fallback matcher.
            extra = " AND (d.payload IS NOT NULL OR r.id IN (SELECT rowid FROM record_search WHERE record_search MATCH ?))"
            values.append(" AND ".join('"'+term+'"' for term in indexed))
        rows = conn.execute("""SELECT r.*, d.payload FROM research_records r
            LEFT JOIN record_details d ON r.id=d.id WHERE r.kind=COALESCE(?,r.kind)"""
            +extra+" ORDER BY r.updated_at DESC,r.id DESC",values).fetchall()
        return [{k:v for k,v in dict(row).items() if k!="payload"} for row in rows if all(
            term in " ".join((row["title"],row["content"],row["payload"] or "")).casefold()
            for term in terms)]

def update(ident,title,content,paper_id='',path=None,*,details=None):
    if not title.strip(): raise ValueError('标题不能为空')
    with closing(sqlite3.connect(migrate(path),timeout=10)) as c, c:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("UPDATE research_records SET title=?,content=?,paper_id=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(title.strip(),content,paper_id.strip(),ident))
        record_metadata.write(c,ident,details)

def delete(ident,path=None):
    with closing(sqlite3.connect(migrate(path),timeout=10)) as c, c:
        c.execute('PRAGMA foreign_keys=ON')
        c.execute('DELETE FROM research_records WHERE id=?',(ident,))

def markdown(record):
    return '# '+record['title']+'\n\n关联论文：'+(record['paper_id'] or '未填写')+'\n\n'+record['content']+'\n'


def understanding_graph(content):
    """Render supplied Markdown sections as safe Graphviz text labels."""
    import json
    names=['研究问题','核心方法','输入与输出','实验结果','局限与疑问','我的理解和想法']
    sections={}
    active=None
    for line in content.splitlines():
        if line.startswith('## '): active=line[3:].strip(); sections.setdefault(active,[])
        elif active and line.strip(): sections[active].append(line.strip())
    lines=['digraph {', 'rankdir=LR;', 'node [shape=box, style="rounded"];']
    for i,name in enumerate(names):
        value=' '.join(sections.get(name,[]))[:140] or '待填写'
        label=json.dumps(name+'\n'+value,ensure_ascii=False)
        lines.append(f'n{i} [label={label}];')
        if i: lines.append(f'n{i-1} -> n{i};')
    return '\n'.join(lines+['}'])
