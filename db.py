"""SQLite storage for the local research workbench."""
import os
from contextlib import closing
import sqlite3
from pathlib import Path
from contextvars import ContextVar

_workspace_root = ContextVar("ai4robot_workspace_root", default=None)

def set_workspace_root(path=None):
    """Bind one execution context; never change the process environment per visitor."""
    return _workspace_root.set(Path(path).resolve() if path is not None else None)

def reset_workspace_root(token):
    _workspace_root.reset(token)

PROJECT_ROOT = Path(__file__).resolve().parent
KINDS = ("paper", "project", "news", "experiment")

def data_root():
    if (root := _workspace_root.get()) is not None:
        return root
    if os.environ.get("AI4ROBOT_RUNTIME") == "public":
        raise RuntimeError("在线工作区尚未绑定，请重新打开工作台")
    value = os.environ.get("AI4ROBOT_DATA_ROOT")
    return Path(value).expanduser().resolve() if value else PROJECT_ROOT

def database_path():
    return data_root() / "database" / "research.db"

def init_db(path=None):
    path = Path(path) if path is not None else database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS resources (
            id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL,
            url TEXT, summary TEXT, status TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
    return path

def counts(path=None):
    path = init_db(path)
    result = dict.fromkeys(KINDS, 0)
    with closing(sqlite3.connect(path)) as conn, conn:
        for kind, count in conn.execute("SELECT kind, COUNT(*) FROM resources GROUP BY kind"):
            if kind in result:
                result[kind] = count
    return result

if __name__ == "__main__":
    print(f"Database initialized: {init_db()}")
