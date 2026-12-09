"""Online SQLite snapshot and offline restore into an unused path."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
from db import database_path

def copy_database(source, destination):
    source, destination = Path(source).resolve(),Path(destination).resolve()
    if not source.is_file():
        raise ValueError("找不到源数据库")
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(destination)) as dst:
            if src.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("源数据库完整性检查失败")
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("备份完整性检查失败")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return destination

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("destination",type=Path)
    parser.add_argument("--source",type=Path,default=database_path())
    args=parser.parse_args()
    print(copy_database(args.source,args.destination))

if __name__ == "__main__":
    main()
