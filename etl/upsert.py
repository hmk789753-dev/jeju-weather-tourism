"""적재 공통: 임시표(staging) → UPSERT.

다시 실행해도 안전하게 (같은 원본이면 DB가 바뀌지 않음):
1. 대상 테이블과 같은 모양의 임시표를 만들고 (트랜잭션이 끝나면 자동 삭제)
2. 원본 행을 임시표에 COPY
3. 기본키 기준으로 대상 테이블에 INSERT ... ON CONFLICT DO UPDATE
   - 새 키 → 추가, 값이 바뀐 키 → 수정, 값이 같은 키 → 건드리지 않음
   - DROP / TRUNCATE 를 쓰지 않으므로 다른 테이블이 건 외래키·뷰·설명(COMMENT)이 그대로 남음
4. 원본에서 사라진 키는 지우지 않음 (지워야 하면 따로 확인 후 DELETE)

사용: with conn.transaction(): n = upsert(conn, '테이블', ['컬럼', ...], ['기본키', ...], 행들)
"""
from psycopg import sql


def upsert(conn, table: str, cols: list[str], pk: list[str], rows) -> dict:
    """rows(튜플들, cols 순서)를 table 에 UPSERT. {'rows','inserted','updated','unchanged'} 를 돌려줌."""
    t, stage = sql.Identifier(table), sql.Identifier(f'_stage_{table}')
    c_list = sql.SQL(', ').join(map(sql.Identifier, cols))
    rest = [c for c in cols if c not in pk]
    conn.execute(sql.SQL('CREATE TEMP TABLE {} (LIKE {} INCLUDING DEFAULTS) ON COMMIT DROP').format(stage, t))
    n = 0
    with conn.cursor() as cur, cur.copy(sql.SQL('COPY {} ({}) FROM STDIN').format(stage, c_list)) as cp:
        for r in rows:
            cp.write_row(r)
            n += 1
    if rest:
        set_ = sql.SQL(', ').join(sql.SQL('{0} = EXCLUDED.{0}').format(sql.Identifier(c)) for c in rest)
        old = sql.SQL(', ').join(sql.SQL('{}.{}').format(t, sql.Identifier(c)) for c in rest)
        new = sql.SQL(', ').join(sql.SQL('EXCLUDED.{}').format(sql.Identifier(c)) for c in rest)
        action = sql.SQL('DO UPDATE SET {} WHERE ({}) IS DISTINCT FROM ({})').format(
            set_, sql.SQL('ROW({})').format(old), sql.SQL('ROW({})').format(new))
    else:
        action = sql.SQL('DO NOTHING')
    q = sql.SQL('INSERT INTO {t} AS {t} ({c}) SELECT {c} FROM {s} ON CONFLICT ({pk}) {a} RETURNING (xmax = 0) AS ins').format(
        t=t, c=c_list, s=stage, pk=sql.SQL(', ').join(map(sql.Identifier, pk)), a=action)
    res = [r[0] if isinstance(r, tuple) else r['ins'] for r in conn.execute(q).fetchall()]
    ins = sum(1 for x in res if x)
    upd = len(res) - ins
    conn.execute(sql.SQL('DROP TABLE {}').format(stage))   # 한 트랜잭션에서 같은 표를 또 올릴 때를 위해
    return {'rows': n, 'inserted': ins, 'updated': upd, 'unchanged': n - ins - upd}


def log(conn, table: str, result: dict, by: str, note: str) -> None:
    """data_update_log 에 이력 한 줄 (몇 행 중 추가·수정·그대로 몇 개인지 포함)."""
    msg = f"{note} [재실행 방식: 임시표→UPSERT, 추가 {result['inserted']:,} · 수정 {result['updated']:,} · 그대로 {result['unchanged']:,}]"
    conn.execute('INSERT INTO data_update_log (table_name, row_count, updated_by, note) VALUES (%s, %s, %s, %s)',
                 (table, result['rows'], by, msg))
