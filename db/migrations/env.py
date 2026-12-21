"""Alembic 실행 설정.

- 접속 정보: 레포 루트 .env 의 PGHOST · PGPORT · PGDATABASE · PGUSER · PGPASSWORD
  (백엔드 backend/app/db.py 와 같은 값. 비밀번호를 코드나 alembic.ini 에 쓰지 않음)
- ORM 모델은 쓰지 않으므로 target_metadata 는 None → 마이그레이션은 손으로(op.*) 작성
"""
from pathlib import Path

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine, pool

# db/migrations/env.py → 레포 루트의 .env
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# 주소에 접속 정보를 넣지 않으면 psycopg 가 PG* 환경 변수를 그대로 사용
URL = "postgresql+psycopg://"
target_metadata = None


def run_migrations_offline() -> None:
    """DB에 접속하지 않고 실행할 SQL만 출력 (alembic upgrade head --sql)."""
    context.configure(url="postgresql+psycopg://", target_metadata=target_metadata,
                      literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(URL, poolclass=pool.NullPool, connect_args={"connect_timeout": 5})
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
