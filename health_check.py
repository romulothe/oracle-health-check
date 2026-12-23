"""
Oracle Health Check - coleta métricas básicas e gera relatório em Markdown.
Uso: python health_check.py
"""
import os
import oracledb
from datetime import datetime

DB_USER = os.getenv("DB_USER", "system")
DB_PASSWORD = os.getenv("DB_PASSWORD", "OraclePass1")
DB_DSN = os.getenv("DB_DSN", "localhost:1523/XEPDB1")

def connect():
    return oracledb.connect(
        user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN,
    )

QUERIES = {
    "tablespace_usage": """
        SELECT
            df.tablespace_name,
            ROUND(df.max_mb, 2) AS max_mb,
            ROUND(df.alloc_mb - NVL(fs.free_mb, 0), 2) AS used_mb,
            ROUND((df.alloc_mb - NVL(fs.free_mb, 0)) / df.max_mb * 100, 2) AS used_pct
        FROM
            (
                SELECT
                    tablespace_name,
                    SUM(bytes) / 1024 / 1024 AS alloc_mb,
                    SUM(
                        CASE
                            WHEN autoextensible = 'YES' THEN GREATEST(bytes, maxbytes)
                            ELSE bytes
                        END
                    ) / 1024 / 1024 AS max_mb
                FROM
                    dba_data_files
                GROUP BY
                    tablespace_name
            ) df
        LEFT JOIN
            (
                SELECT
                    tablespace_name,
                    SUM(bytes) / 1024 / 1024 AS free_mb
                FROM
                    dba_free_space
                GROUP BY
                    tablespace_name
            ) fs
            ON df.tablespace_name = fs.tablespace_name
        ORDER BY
            used_pct DESC
    """,
    "top_sql_buffer_gets": """
        SELECT * FROM (
            SELECT sql_id, executions, buffer_gets,
                   ROUND(elapsed_time/1000000, 2) AS elapsed_s,
                   SUBSTR(sql_text, 1, 80)        AS sql_text
            FROM   v$sql
            WHERE  executions > 0
            ORDER BY buffer_gets DESC                
        )   WHERE ROWNUM <= 10
    """, 
    "top_wait_events": """
        SELECT * FROM (
            SELECT event, total_waits,
                   ROUND(time_waited_micro/1000000, 2) AS time_waited_s
            FROM v$system_event
            WHERE wait_class != 'Idle'
            ORDER BY time_waited_micro DESC
        )   WHERE ROWNUM <= 10
    """,
    "blocked_sessions": """
        SELECT blocking_session, sid, serial#,
               username, event, seconds_in_wait
        FROM v$session
        WHERE blocking_session IS NOT NULL
    """,
    "invalid_objects": """
        SELECT owner, object_type, COUNT(*) AS qty
        FROM dba_objects
        WHERE status = 'INVALID'
        GROUP BY owner, object_type
        ORDER BY qty DESC
    """,
    "inactive_sessions": """
        SELECT COUNT(*) AS inactive_sessions
        FROM v$session
        WHERE status = 'INACTIVE' AND type = 'USER'
    """,
}

def fetch_all(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)
        cols = [d[0].lower() for d in cur.description]
        rows = cur.fetchall()
    return cols, rows

def md_table(cols, rows):
    if not rows:
        return "_Nenhum registro._\n"
    header = "| " + " | ".join(cols) + " |"
    sep = "|" + "|".join(["---"] * len(cols)) + "|"
    body = "\n".join(
        "| " + " | ".join(str(v) for v in row) + " |" for row in rows
    )
    return f"{header}\n{sep}\n{body}\n"

def traffic_light(results):
    checks = []
    
    ts = results["tablespace_usage"][1]
    max_pct = max((r[3] for r in ts), default=0)
    if max_pct >= 85:
        checks.append(("🔴", f"Tablespace mais cheio: {max_pct}%"))
    elif max_pct >= 75:
        checks.append(("🟡", f"Tablespace mais cheio: {max_pct}%"))
    else:
        checks.append(("🟢", f"Tablespaces saudáveis (máx {max_pct}%)"))

    blocked = results["blocked_sessions"][1]
    checks.append(("🔴" if blocked else "🟢",
                    f"Sessões bloqueadas: {len(blocked)}"))
    inv = results["invalid_objects"][1]
    checks.append(("🟡" if inv else "🟢",
                    f"Objetos inválidos: {sum(r[2] for r in inv)}"))
    inactive = results["inactive_sessions"][1][0][0]
    checks.append(("🟡" if inactive > 50 else "🟢",
                    f"Sessões inativas de usuário: {inactive}"))
    return checks

def main():
    ts = datetime.now().strftime("%Y%m%d-%H%M")
    report_path = f"reports/report-{ts}.md"
    
    with connect() as conn:
        results = {name: fetch_all(conn, sql) for name, sql in QUERIES.items()}
        
    lines = [
        f"# Oracle Health Check - {datetime.now():%Y-%m-%d %H:%M}",
        "",
        "## Resumo",
        "",
    ]
    for icon, msg in traffic_light(results):
        lines.append(f"- {icon} {msg}")
        
    titles = {
        "tablespace_usage": "Uso de Tablespaces",
        "top_sql_buffer_gets": "Top 10 SQL por BUFFER_GETS",
        "top_wait_events": "Top 10 Wait Events",
        "blocked_sessions": "Sessões Bloqueadas",
        "invalid_objects": "Objetos Inválidos",
        "inactive_sessions": "Sessões Inativas de Usuário",
    }
    for name, (cols, rows) in results.items():
        lines.append(f"\n## {titles[name]}\n")
        lines.append(md_table(cols, rows))
        
    os.makedirs("reports", exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
        
    print(f"Relatório gerado: {report_path}")
    
if __name__ == "__main__":
    main()