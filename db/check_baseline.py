"""마이그레이션이 팀 DB 구조를 그대로 다시 만드는지 확인 (팀 DB는 바꾸지 않음).

    cd db
    python check_baseline.py

1. `alembic upgrade head --sql` 로 마이그레이션이 실행할 SQL을 만든다 (DB 접속 없음)
2. 팀 DB에서 트랜잭션을 열고 임시 스키마(alembic_check)에 그 SQL을 실행한다
3. 진짜 테이블(public)과 열 · 제약조건 · 인덱스 · 테이블 설명을 하나씩 비교한다
4. 끝나면 ROLLBACK → 임시 스키마는 남지 않는다 (COMMIT 하지 않음)
"""
import re
import subprocess
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

HERE = Path(__file__).resolve().parent
load_dotenv(HERE.parent / ".env")

COLUMNS = """
select table_name, column_name, data_type, is_nullable,
       coalesce(character_maximum_length, 0), coalesce(numeric_precision, 0), coalesce(numeric_scale, 0), is_identity,
       regexp_replace(coalesce(column_default, ''), '[a-z_]+\\.', ''),
       coalesce(col_description((quote_ident(table_schema) || '.' || quote_ident(table_name))::regclass, ordinal_position), '')
from information_schema.columns
where table_schema = %s and table_name <> 'alembic_version'"""
CONSTRAINTS = """
select table_name, constraint_type, constraint_name
from information_schema.table_constraints
where table_schema = %s and table_name <> 'alembic_version'
  and constraint_type in ('PRIMARY KEY', 'FOREIGN KEY', 'UNIQUE', 'CHECK') and constraint_name not like '%%_not_null'"""
INDEXES = """
select tablename, indexname, regexp_replace(indexdef, ' ON [a-z_]+\\.', ' ON ')
from pg_indexes where schemaname = %s and tablename <> 'alembic_version'"""
TABLES = """
select c.relname, coalesce(obj_description(c.oid), '')
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = %s and c.relkind = 'r' and c.relname <> 'alembic_version'"""


def main() -> int:
    out = subprocess.run([sys.executable, "-m", "alembic", "-c", str(HERE / "alembic.ini"), "upgrade", "head", "--sql"],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    sql = re.sub(r"^(BEGIN|COMMIT);\s*$", "", out, flags=re.M)   # 트랜잭션은 이 스크립트가 직접 관리

    ok = True
    with psycopg.connect(row_factory=dict_row, connect_timeout=5) as conn:
        try:
            conn.execute("create schema alembic_check")
            conn.execute("set local search_path to alembic_check")
            conn.execute(sql)
            for name, q in [("열", COLUMNS), ("제약조건", CONSTRAINTS), ("인덱스", INDEXES), ("테이블·설명", TABLES)]:
                real = {tuple(r.values()) for r in conn.execute(q, ("public",)).fetchall()}
                made = {tuple(r.values()) for r in conn.execute(q, ("alembic_check",)).fetchall()}
                diff = real ^ made
                print(f"{name}: 팀 DB {len(real)} / 마이그레이션 {len(made)} / 차이 {len(diff)}")
                for d in sorted(diff, key=str)[:10]:
                    print("   ", "팀 DB에만" if d in real else "마이그레이션에만", d)
                ok = ok and not diff
        finally:
            conn.rollback()
    print("결과:", "같음 — 마이그레이션으로 팀 DB 구조를 그대로 만들 수 있음" if ok
          else "다름 — 팀 DB 구조가 바뀌었으면 새 마이그레이션을 추가하세요")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
