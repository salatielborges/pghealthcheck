"""
Gerador de outputs finais: reindex.sql, vacuum.sql, analyze.sql, HTML, CSV.
"""
import os
import csv
import json
import io
from datetime import datetime
from typing import Any

from app.config import settings


def _report_dir(audit_id: str) -> str:
    d = os.path.join(settings.data_dir, "reports", audit_id)
    os.makedirs(d, exist_ok=True)
    return d


def generate_reindex_sql(phase1: dict, phase2: list, thresholds: dict) -> str:
    lines = [
        "-- reindex.sql — Gerado automaticamente pelo PostgreSQL Healthcheck",
        f"-- Data: {datetime.utcnow().isoformat()}",
        "-- REVISE antes de executar! Todos os comandos são CONCURRENTLY (sem lock exclusivo)",
        "-- Execute um por vez e monitore o progresso com pg_stat_progress_create_index",
        "",
    ]

    bloat_threshold = thresholds.get("bloat_threshold_pct", 30)

    # Índices inválidos (prioridade máxima)
    reindex_recs = phase1.get("21_reindex_recommendation", [])
    if isinstance(reindex_recs, list):
        for rec in reindex_recs:
            if isinstance(rec, dict) and rec.get("recommendation", "").startswith("INVALID"):
                schema = rec.get("schema_name", "public")
                index = rec.get("index_name", "")
                size = rec.get("index_size", "")
                lines.append(f"-- INVALID index — {schema}.{index} ({size})")
                lines.append(f'REINDEX INDEX CONCURRENTLY "{schema}"."{index}";')
                lines.append("")

    # Índices bloated (da fase 2)
    if isinstance(phase2, list):
        for idx in phase2:
            if isinstance(idx, dict) and not idx.get("error"):
                bloat = idx.get("bloat_pct", 0) or 0
                if bloat >= bloat_threshold:
                    schema = idx.get("schema_name", "public")
                    name = idx.get("index_name", "")
                    size_bytes = idx.get("index_size_bytes", 0)
                    size_mb = round(size_bytes / 1024 / 1024, 1)
                    lines.append(f"-- bloat {bloat}% — {schema}.{name} ({size_mb} MB)")
                    lines.append(f'REINDEX INDEX CONCURRENTLY "{schema}"."{name}";')
                    lines.append("")

    if len(lines) <= 5:
        lines.append("-- Nenhum índice com bloat acima do threshold encontrado")

    return "\n".join(lines)


def generate_vacuum_sql(phase1: dict, thresholds: dict) -> str:
    lines = [
        "-- vacuum.sql — Gerado automaticamente pelo PostgreSQL Healthcheck",
        f"-- Data: {datetime.utcnow().isoformat()}",
        "-- REVISE antes de executar! Execute em janelas de baixo uso",
        "",
    ]

    threshold = thresholds.get("dead_tuple_threshold", 10000)
    vacuum_data = phase1.get("10_vacuum", [])

    if isinstance(vacuum_data, list):
        for row in vacuum_data:
            if isinstance(row, dict) and row.get("dead_tuples", 0) >= threshold:
                schema = row.get("schema_name", "public")
                table = row.get("table_name", "")
                dead = row.get("dead_tuples", 0)
                lines.append(f"-- dead_tuples: {dead:,} — {schema}.{table}")
                lines.append(f'VACUUM (ANALYZE, VERBOSE) "{schema}"."{table}";')
                lines.append("")

    if len(lines) <= 4:
        lines.append("-- Nenhuma tabela com dead tuples acima do threshold")

    return "\n".join(lines)


def generate_analyze_sql(phase1: dict, thresholds: dict) -> str:
    lines = [
        "-- analyze.sql — Gerado automaticamente pelo PostgreSQL Healthcheck",
        f"-- Data: {datetime.utcnow().isoformat()}",
        "",
    ]

    analyze_data = phase1.get("22_analyze_recommendation", [])
    if isinstance(analyze_data, list):
        for row in analyze_data:
            if isinstance(row, dict) and "OK" not in (row.get("analyze_status") or ""):
                schema = row.get("schema_name", "public")
                table = row.get("table_name", "")
                status = row.get("analyze_status", "")
                lines.append(f"-- {status} — {schema}.{table}")
                lines.append(f'ANALYZE "{schema}"."{table}";')
                lines.append("")

    if len(lines) <= 3:
        lines.append("-- Nenhuma tabela necessitando ANALYZE urgente")

    return "\n".join(lines)


def generate_csv(phase1: dict, phase2: list, phase3: list) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)

    # Seção: índices grandes com bloat
    writer.writerow(["## TOP INDEXES BY BLOAT (pgstatindex)"])
    writer.writerow(["schema", "index", "size_bytes", "bloat_pct", "leaf_pages",
                     "empty_pages", "avg_leaf_density"])
    for row in (phase2 or []):
        if isinstance(row, dict) and not row.get("error"):
            writer.writerow([
                row.get("schema_name"), row.get("index_name"),
                row.get("index_size_bytes"), row.get("bloat_pct"),
                row.get("leaf_pages"), row.get("empty_pages"),
                row.get("avg_leaf_density"),
            ])

    writer.writerow([])
    writer.writerow(["## TOP TABLES BY DEAD TUPLES (pgstattuple)"])
    writer.writerow(["schema", "table", "tuple_count", "dead_tuple_count",
                     "dead_tuple_percent", "free_percent"])
    for row in (phase3 or []):
        if isinstance(row, dict) and not row.get("error"):
            writer.writerow([
                row.get("schema_name"), row.get("table_name"),
                row.get("tuple_count"), row.get("dead_tuple_count"),
                row.get("dead_tuple_percent"), row.get("free_percent"),
            ])

    return buf.getvalue()


def _safe_float(val, default=0.0):
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _safe_int(val, default=0):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def generate_html(phase1: dict, phase2: list, phase3: list,
                  summary: dict, host: str, database: str) -> str:
    report_time = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    db_size = summary.get("db_size", "N/A")
    pg_version = summary.get("pg_version", "N/A")
    cache_hit = _safe_float(summary.get("cache_hit_ratio_pct"), 0.0)
    deadlocks = _safe_int(summary.get("deadlocks"), 0)
    invalid_idx = _safe_int(summary.get("invalid_indexes"), 0)
    unused_idx = _safe_int(summary.get("unused_indexes"), 0)
    total_tables = _safe_int(summary.get("total_tables"), 0)
    total_indexes = _safe_int(summary.get("total_indexes"), 0)
    max_xid = _safe_int(summary.get("max_xid_age"), 0)
    archive_failures = _safe_int(summary.get("archive_failures"), 0)

    # Calcula economia estimada da fase 2
    savings_bytes = sum(
        (r.get("index_size_bytes", 0) or 0) - (r.get("estimated_size_after_reindex", 0) or 0)
        for r in (phase2 or [])
        if isinstance(r, dict) and not r.get("error") and (r.get("bloat_pct") or 0) > 0
    )
    savings_gb = round(savings_bytes / 1024 / 1024 / 1024, 2)

    def _badge(value, ok_fn) -> str:
        color = "ok" if ok_fn(value) else "warn"
        return f'<span class="badge {color}">{value}</span>'

    def _table_html(rows: list, columns: list[tuple[str, str]]) -> str:
        if not rows or not isinstance(rows[0], dict):
            return "<p class='empty'>Sem dados</p>"
        html = "<div class='table-wrap'><table><thead><tr>"
        for _, label in columns:
            html += f"<th>{label}</th>"
        html += "</tr></thead><tbody>"
        for row in rows[:100]:
            html += "<tr>"
            for key, _ in columns:
                val = row.get(key, "")
                html += f"<td>{val if val is not None else ''}</td>"
            html += "</tr>"
        html += "</tbody></table></div>"
        return html

    indexes_html = _table_html(
        sorted([r for r in (phase2 or []) if isinstance(r, dict) and not r.get("error")],
               key=lambda x: x.get("bloat_pct") or 0, reverse=True),
        [("schema_name", "Schema"), ("index_name", "Index"),
         ("index_size_bytes", "Size (bytes)"), ("bloat_pct", "Bloat %"),
         ("avg_leaf_density", "Leaf Density"), ("leaf_pages", "Leaf Pages"),
         ("empty_pages", "Empty Pages")]
    )

    tables_html = _table_html(
        phase1.get("05_tables", [])[:50],
        [("schema_name", "Schema"), ("table_name", "Table"),
         ("total_size", "Total"), ("live_tuples", "Live"), ("dead_tuples", "Dead"),
         ("dead_ratio_pct", "Dead %"), ("last_autovacuum", "Last Autovacuum")]
    )

    unused_html = _table_html(
        phase1.get("23_unused_indexes", []),
        [("schema_name", "Schema"), ("table_name", "Table"), ("index_name", "Index"),
         ("index_size", "Size"), ("idx_scan", "Scans"), ("index_def", "Definition")]
    )

    xid_html = _table_html(
        phase1.get("28_xid", [])[:20],
        [("schema_name", "Schema"), ("table_name", "Table"),
         ("xid_age", "XID Age"), ("xid_status", "Status"), ("total_size", "Size")]
    )

    vacuum_html = _table_html(
        phase1.get("10_vacuum", [])[:50],
        [("schema_name", "Schema"), ("table_name", "Table"),
         ("dead_tuples", "Dead Tuples"), ("dead_ratio_pct", "Dead %"),
         ("last_autovacuum", "Last Autovacuum"), ("vacuum_status", "Status")]
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PostgreSQL Healthcheck — {database}@{host}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Segoe UI',system-ui,sans-serif;background:#0f172a;color:#e2e8f0;line-height:1.5}}
.header{{background:linear-gradient(135deg,#1e40af,#7c3aed);padding:2rem;color:#fff}}
.header h1{{font-size:1.8rem;font-weight:700}}
.header .meta{{opacity:.8;font-size:.9rem;margin-top:.5rem}}
.content{{max-width:1400px;margin:0 auto;padding:1.5rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem;margin:1.5rem 0}}
.card{{background:#1e293b;border-radius:.75rem;padding:1.25rem;border:1px solid #334155}}
.card .label{{font-size:.75rem;color:#94a3b8;text-transform:uppercase;letter-spacing:.05em}}
.card .value{{font-size:1.75rem;font-weight:700;margin-top:.25rem}}
.card.danger .value{{color:#f87171}}
.card.warning .value{{color:#fbbf24}}
.card.ok .value{{color:#34d399}}
.card.info .value{{color:#60a5fa}}
.savings{{background:linear-gradient(135deg,#065f46,#047857);border-radius:.75rem;padding:1.5rem;margin:1rem 0;border:1px solid #059669}}
.savings h3{{color:#6ee7b7;font-size:1.1rem}}
.savings .amount{{font-size:2.5rem;font-weight:800;color:#fff;margin:.5rem 0}}
.section{{background:#1e293b;border-radius:.75rem;margin:1rem 0;border:1px solid #334155;overflow:hidden}}
.section-header{{padding:1rem 1.25rem;cursor:pointer;display:flex;justify-content:space-between;align-items:center;background:#1e293b;user-select:none}}
.section-header:hover{{background:#273549}}
.section-header h2{{font-size:1rem;font-weight:600}}
.section-body{{padding:0 1.25rem 1.25rem;display:none}}
.section-body.open{{display:block}}
.table-wrap{{overflow-x:auto;margin-top:1rem}}
table{{width:100%;border-collapse:collapse;font-size:.82rem}}
th{{background:#0f172a;padding:.6rem .75rem;text-align:left;color:#94a3b8;font-weight:600;white-space:nowrap}}
td{{padding:.5rem .75rem;border-bottom:1px solid #1e293b;vertical-align:top;white-space:nowrap}}
tr:hover td{{background:#273549}}
.badge{{padding:.2rem .6rem;border-radius:9999px;font-size:.75rem;font-weight:600}}
.badge.ok{{background:#065f46;color:#6ee7b7}}
.badge.warn{{background:#78350f;color:#fde68a}}
.badge.danger{{background:#7f1d1d;color:#fca5a5}}
.empty{{color:#64748b;font-style:italic;padding:1rem 0}}
.chevron{{transition:transform .2s}}
.open .chevron{{transform:rotate(90deg)}}
footer{{text-align:center;padding:2rem;color:#64748b;font-size:.8rem}}
</style>
</head>
<body>
<div class="header">
  <h1>PostgreSQL Healthcheck</h1>
  <div class="meta">
    <strong>{database}</strong> @ {host} &nbsp;|&nbsp;
    {pg_version} &nbsp;|&nbsp;
    Gerado em {report_time}
  </div>
</div>
<div class="content">
  <div class="cards">
    <div class="card info"><div class="label">Tamanho DB</div><div class="value">{db_size}</div></div>
    <div class="card info"><div class="label">Tabelas</div><div class="value">{total_tables}</div></div>
    <div class="card info"><div class="label">Índices</div><div class="value">{total_indexes}</div></div>
    <div class="card {'danger' if (invalid_idx or 0) > 0 else 'ok'}"><div class="label">Índices Inválidos</div><div class="value">{invalid_idx}</div></div>
    <div class="card {'warning' if (unused_idx or 0) > 10 else 'ok'}"><div class="label">Índices Não Usados</div><div class="value">{unused_idx}</div></div>
    <div class="card {'ok' if cache_hit >= 95 else 'warning'}"><div class="label">Cache Hit %</div><div class="value">{cache_hit}%</div></div>
    <div class="card {'danger' if deadlocks > 0 else 'ok'}"><div class="label">Deadlocks</div><div class="value">{deadlocks}</div></div>
    <div class="card {'danger' if archive_failures > 0 else 'ok'}"><div class="label">Archive Falhas</div><div class="value">{archive_failures}</div></div>
    <div class="card {'danger' if max_xid > 1500000000 else 'warning' if max_xid > 1000000000 else 'ok'}"><div class="label">Max XID Age</div><div class="value">{max_xid:,}</div></div>
  </div>

  {'<div class="savings"><h3>Economia estimada com REINDEX</h3><div class="amount">' + str(savings_gb) + ' GB</div><p>Baseado em bloat detectado pelo pgstatindex()</p></div>' if savings_gb > 0 else ''}

  <div class="section" id="s-indexes">
    <div class="section-header" onclick="toggle('s-indexes')">
      <h2>&#x1F4CA; Top Índices por Bloat (pgstatindex)</h2>
      <span class="chevron">&#9654;</span>
    </div>
    <div class="section-body">{indexes_html}</div>
  </div>

  <div class="section" id="s-tables">
    <div class="section-header" onclick="toggle('s-tables')">
      <h2>&#x1F4C4; Top Tabelas por Tamanho</h2>
      <span class="chevron">&#9654;</span>
    </div>
    <div class="section-body">{tables_html}</div>
  </div>

  <div class="section" id="s-unused">
    <div class="section-header" onclick="toggle('s-unused')">
      <h2>&#x1F6AB; Índices Não Usados</h2>
      <span class="chevron">&#9654;</span>
    </div>
    <div class="section-body">{unused_html}</div>
  </div>

  <div class="section" id="s-vacuum">
    <div class="section-header" onclick="toggle('s-vacuum')">
      <h2>&#x1F9F9; Status de Vacuum</h2>
      <span class="chevron">&#9654;</span>
    </div>
    <div class="section-body">{vacuum_html}</div>
  </div>

  <div class="section" id="s-xid">
    <div class="section-header" onclick="toggle('s-xid')">
      <h2>&#x26A0;&#xFE0F; XID Wraparound Risk</h2>
      <span class="chevron">&#9654;</span>
    </div>
    <div class="section-body">{xid_html}</div>
  </div>
</div>
<footer>PostgreSQL Healthcheck &mdash; Todos os scripts são somente leitura. Revise os arquivos .sql antes de executar.</footer>
<script>
function toggle(id) {{
  const s = document.getElementById(id);
  const b = s.querySelector('.section-body');
  b.classList.toggle('open');
}}
// Abrir primeira seção automaticamente
document.querySelector('.section-body').classList.add('open');
</script>
</body>
</html>"""


def save_all(audit_id: str, phase1: dict, phase2: list, phase3: list,
             thresholds: dict, host: str, database: str):
    d = _report_dir(audit_id)

    # Sumário da fase 1 (script 30)
    summary_rows = phase1.get("30_report", [])
    summary = summary_rows[0] if isinstance(summary_rows, list) and summary_rows else {}

    # Salvar arquivos
    with open(os.path.join(d, "report.reindex.sql"), "w", encoding="utf-8") as f:
        f.write(generate_reindex_sql(phase1, phase2, thresholds))

    with open(os.path.join(d, "report.vacuum.sql"), "w", encoding="utf-8") as f:
        f.write(generate_vacuum_sql(phase1, thresholds))

    with open(os.path.join(d, "report.analyze.sql"), "w", encoding="utf-8") as f:
        f.write(generate_analyze_sql(phase1, thresholds))

    with open(os.path.join(d, "report.csv"), "w", encoding="utf-8", newline="") as f:
        f.write(generate_csv(phase1, phase2, phase3))

    with open(os.path.join(d, "report.html"), "w", encoding="utf-8") as f:
        f.write(generate_html(phase1, phase2, phase3, summary, host, database))

    # Salvar JSON completo para acesso via API
    with open(os.path.join(d, "report.json"), "w", encoding="utf-8") as f:
        json.dump({"phase1": phase1, "phase2": phase2, "phase3": phase3,
                   "summary": summary}, f, default=str, ensure_ascii=False)

    return summary
