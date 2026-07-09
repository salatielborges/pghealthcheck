"""Gera PDF completo do relatório de auditoria usando fpdf2."""
import io
from fpdf import FPDF, XPos, YPos

# Mapa de substituição: Unicode -> latin-1 legível
_UNICODE_MAP = {
    "—": "-",   # —  em dash
    "–": "-",   # –  en dash
    "’": "'",   # '  aspas curvas
    "‘": "'",
    "“": '"',   # "  aspas duplas curvas
    "”": '"',
    "≥": ">=",  # ≥
    "≤": "<=",  # ≤
    "≠": "!=",  # ≠
    "×": "x",   # ×
    "✓": "OK",  # ✓
    "✗": "X",   # ✗
    "⚠": "(!)", # ⚠
    "ℹ": "(i)", # ℹ
    "→": "->",  # →
    "●": "*",   # ●
    "•": "-",   # •
    "∞": "inf", # ∞
}

def _safe(text: str) -> str:
    """Converte string para latin-1 substituindo caracteres não suportados."""
    if not text:
        return ""
    for char, repl in _UNICODE_MAP.items():
        text = text.replace(char, repl)
    # Remove qualquer caractere restante fora do latin-1
    return text.encode("latin-1", errors="replace").decode("latin-1")


# ── Paleta de cores (tema claro — para impressão) ────────────────────────────
C_BG        = (255, 255, 255)  # branco
C_CARD      = (241, 245, 249)  # slate-100
C_BORDER    = (203, 213, 225)  # slate-300
C_WHITE     = (15,  23,  42)   # texto principal escuro (slate-900)
C_MUTED     = (100, 116, 139)  # slate-500
C_BLUE      = (37,  99,  235)  # blue-600
C_GREEN     = (5,   150, 105)  # emerald-600
C_YELLOW    = (180, 110, 0)    # amber-700 (escuro p/ legibilidade)
C_RED       = (185, 28,  28)   # red-700

# cabeçalho das tabelas
C_H_BG      = (226, 232, 240)  # slate-200
C_H_TEXT    = (51,  65,  85)   # slate-700

PAGE_W = 210  # A4
PAGE_H = 297
MARGIN = 14
CONTENT_W = PAGE_W - 2 * MARGIN


def _fmt(v, suffix=""):
    if v is None:
        return "-"
    try:
        n = float(v)
        if n == int(n):
            return f"{int(n):,}{suffix}".replace(",", ".")
        return f"{n:,.2f}{suffix}".replace(",", ".")
    except (TypeError, ValueError):
        return _safe(str(v))


def _truncate(s, max_len=45):
    s = _safe(str(s)) if s is not None else "-"
    return s if len(s) <= max_len else s[:max_len - 1] + "."


class AuditPDF(FPDF):
    def __init__(self, title="Relatório PG Healthcheck"):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(MARGIN, MARGIN, MARGIN)
        self._title = title
        self._page_count_alias = "{nb}"

    # ── Cabeçalho e rodapé ───────────────────────────────────────────────────

    def header(self):
        # Linha azul no topo
        self.set_fill_color(*C_BLUE)
        self.rect(0, 0, PAGE_W, 2, "F")
        self.set_y(4)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*C_BLUE)
        self.cell(0, 6, "PG Healthcheck", align="L")
        self.set_text_color(*C_MUTED)
        self.set_font("Helvetica", "", 8)
        self.set_y(4)
        self.cell(0, 6, _safe(self._title), align="R")
        # linha separadora cinza
        self.set_draw_color(*C_BORDER)
        self.set_line_width(0.2)
        self.line(MARGIN, 11, PAGE_W - MARGIN, 11)
        self.ln(10)

    def footer(self):
        self.set_y(-12)
        self.set_draw_color(*C_BORDER)
        self.set_line_width(0.2)
        self.line(MARGIN, PAGE_H - 12, PAGE_W - MARGIN, PAGE_H - 12)
        self.set_font("Helvetica", "", 7)
        self.set_text_color(*C_MUTED)
        self.cell(0, 6, f"Pagina {self.page_no()} / {{nb}} - Gerado automaticamente. Revise antes de executar qualquer script.", align="C")

    # ── Helpers de layout ────────────────────────────────────────────────────

    def section_title(self, text):
        self.ln(3)
        self.set_fill_color(*C_BLUE)
        self.rect(MARGIN, self.get_y(), 3, 6, "F")
        self.set_x(MARGIN + 5)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*C_WHITE)
        self.cell(0, 6, _safe(text), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)

    def sub_title(self, text):
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*C_MUTED)
        self.cell(0, 5, _safe(text).upper(), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)

    def _badge_color(self, level):
        return {
            "critical": C_RED,
            "warning":  C_YELLOW,
            "healthy":  C_GREEN,
        }.get(level, C_MUTED)

    def badge(self, text, color):
        old_x, old_y = self.get_x(), self.get_y()
        w = self.get_string_width(text) + 4
        self.set_fill_color(*color)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 7)
        self.set_xy(old_x, old_y)
        self.cell(w, 4.5, text, align="C", fill=True)
        self.set_text_color(*C_WHITE)

    # ── Componentes reutilizáveis ─────────────────────────────────────────────

    def summary_cards(self, cards, cols=4):
        """cards = list of (label, value, color)"""
        card_w = CONTENT_W / cols
        card_h = 16
        x0 = MARGIN
        for i, (label, value, color) in enumerate(cards):
            col = i % cols
            row = i // cols
            x = x0 + col * card_w
            y = self.get_y() + row * (card_h + 2) if col == 0 else self.get_y()
            if col == 0 and i > 0:
                self.ln(card_h + 2)

            self.set_xy(x, self.get_y())
            # borda do card
            self.set_fill_color(*C_CARD)
            self.set_draw_color(*C_BORDER)
            self.rect(x, self.get_y(), card_w - 1, card_h, "FD")
            # label
            self.set_xy(x + 2, self.get_y() + 2)
            self.set_font("Helvetica", "", 6)
            self.set_text_color(*C_MUTED)
            self.cell(card_w - 3, 4, label.upper())
            # value
            self.set_xy(x + 2, self.get_y() + 4)
            self.set_font("Helvetica", "B", 10)
            self.set_text_color(*color)
            self.cell(card_w - 3, 6, str(value))

        remaining = len(cards) % cols
        rows_used = (len(cards) - 1) // cols + 1
        self.set_xy(MARGIN, self.get_y() + card_h + 2)

    def table(self, columns, rows, col_widths=None, max_rows=None):
        """
        columns: list of str
        rows:    list of list of str
        col_widths: list of float (fractions, must sum to 1.0)
        """
        if not rows:
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(*C_MUTED)
            self.cell(0, 6, "  Nenhum dado disponível.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.ln(2)
            return

        if col_widths is None:
            col_widths = [1 / len(columns)] * len(columns)

        widths = [CONTENT_W * w for w in col_widths]
        row_h = 5.5

        # Header
        self.set_fill_color(*C_H_BG)
        self.set_draw_color(*C_BORDER)
        self.set_font("Helvetica", "B", 7)
        self.set_text_color(*C_H_TEXT)
        x0 = MARGIN
        y0 = self.get_y()
        for col, w in zip(columns, widths):
            self.set_xy(self.get_x(), y0)
            self.cell(w, row_h, f" {col}", border="B", fill=True)
        self.ln(row_h)

        # Rows
        display_rows = rows[:max_rows] if max_rows else rows
        for ri, row in enumerate(display_rows):
            if self.get_y() > PAGE_H - 25:
                self.add_page()
                # Re-draw header on new page
                self.set_fill_color(*C_H_BG)
                self.set_font("Helvetica", "B", 7)
                self.set_text_color(*C_H_TEXT)
                for col, w in zip(columns, widths):
                    self.cell(w, row_h, f" {col}", border="B", fill=True)
                self.ln(row_h)

            fill = ri % 2 == 0
            self.set_fill_color(*(C_CARD if fill else (255, 255, 255)))
            self.set_font("Helvetica", "", 7)
            self.set_text_color(*C_WHITE)
            for cell_val, w in zip(row, widths):
                self.cell(w, row_h, f" {_truncate(cell_val, int(w / 2.2))}", fill=True)
            self.ln(row_h)

        if max_rows and len(rows) > max_rows:
            self.set_font("Helvetica", "I", 7)
            self.set_text_color(*C_MUTED)
            self.cell(0, 5, f"  ... e mais {len(rows) - max_rows} linhas omitidas.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(3)

    def issue_list(self, issues):
        for issue in issues:
            color = C_RED if issue.get("level") == "critical" else C_YELLOW
            self.set_fill_color(*color)
            self.rect(MARGIN, self.get_y() + 1.5, 2.5, 2.5, "F")
            self.set_x(MARGIN + 5)
            self.set_font("Helvetica", "", 8)
            self.set_text_color(*color)
            self.multi_cell(CONTENT_W - 5, 5, _safe(issue.get("msg", "")), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)


# ── Função principal ─────────────────────────────────────────────────────────

def generate_pdf(data: dict) -> bytes:
    host       = data.get("host") or "-"
    database   = data.get("database") or "-"
    started    = (data.get("started_at") or "")[:16].replace("T", " ")
    finished   = (data.get("finished_at") or "")[:16].replace("T", " ")
    summary    = data.get("summary") or {}
    phase1     = data.get("phase1") or {}
    phase2     = data.get("phase2") or []
    phase3     = data.get("phase3") or []

    title = f"{database} @ {host}"
    pdf = AuditPDF(title=title)
    pdf.alias_nb_pages()
    pdf.add_page()

    # ── Capa / metadados ─────────────────────────────────────────────────────
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*C_BLUE)
    pdf.cell(0, 10, "Relatorio de Auditoria PostgreSQL", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*C_BLUE)
    pdf.cell(0, 7, _safe(database), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(*C_MUTED)
    pdf.cell(0, 5, _safe(f"{host}  |  Inicio: {started}  |  Fim: {finished}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)
    pdf.set_draw_color(*C_BORDER)
    pdf.set_line_width(0.3)
    pdf.line(MARGIN, pdf.get_y(), PAGE_W - MARGIN, pdf.get_y())
    pdf.ln(5)

    # ── Sumário executivo ────────────────────────────────────────────────────
    pdf.section_title("Sumário Executivo")

    def _c(val, ok_val=None, warn_val=None):
        """Retorna cor baseada no valor."""
        try:
            v = float(str(val).replace(",", "").replace(".", "").strip()) if val else 0
        except ValueError:
            return C_WHITE
        if ok_val is not None and v == ok_val:
            return C_GREEN
        if warn_val is not None and v >= warn_val:
            return C_YELLOW
        return C_WHITE

    cache = summary.get("cache_hit_ratio_pct") or 0
    try:
        cache_f = float(cache)
    except (ValueError, TypeError):
        cache_f = 0
    cache_color = C_RED if cache_f < 90 else (C_YELLOW if cache_f < 95 else C_GREEN)

    xid = summary.get("max_xid_age") or 0
    try:
        xid_f = float(xid)
    except (ValueError, TypeError):
        xid_f = 0
    xid_color = C_RED if xid_f > 1_500_000_000 else (C_YELLOW if xid_f > 1_000_000_000 else C_WHITE)

    cards = [
        ("Tamanho DB",        summary.get("db_size") or "-",                            C_WHITE),
        ("Tabelas",           _fmt(summary.get("total_tables")),                         C_WHITE),
        ("Índices",           _fmt(summary.get("total_indexes")),                        C_WHITE),
        ("Inválidos",         _fmt(summary.get("invalid_indexes")),
            C_RED if (summary.get("invalid_indexes") or 0) > 0 else C_GREEN),
        ("Não usados",        _fmt(summary.get("unused_indexes")),                       C_YELLOW),
        ("Cache Hit",         f"{cache_f:.2f}%",                                         cache_color),
        ("Dead Tuples",       _fmt(summary.get("total_dead_tuples")),                    C_WHITE),
        ("Deadlocks",         _fmt(summary.get("deadlocks")),
            C_RED if (summary.get("deadlocks") or 0) > 0 else C_GREEN),
        ("Max XID Age",       _fmt(summary.get("max_xid_age")),                          xid_color),
        ("Archive Falhas",    _fmt(summary.get("archive_failures")),
            C_RED if (summary.get("archive_failures") or 0) > 0 else C_GREEN),
        ("Slots Inativos",    _fmt(summary.get("inactive_replication_slots")),
            C_RED if (summary.get("inactive_replication_slots") or 0) > 0 else C_GREEN),
        ("Nunca Analisadas",  _fmt(summary.get("tables_never_analyzed")),
            C_YELLOW if (summary.get("tables_never_analyzed") or 0) > 0 else C_GREEN),
    ]
    pdf.summary_cards(cards, cols=4)
    pdf.ln(4)

    # ── Diagnóstico de saúde ─────────────────────────────────────────────────
    pdf.section_title("Diagnóstico de Saúde")
    issues = _compute_issues(summary, phase1, phase2)
    if issues:
        pdf.issue_list(issues)
    else:
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(*C_GREEN)
        pdf.set_text_color(*C_GREEN)
        pdf.cell(0, 6, "Nenhum problema critico detectado. Banco em boas condicoes.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)

    # ── Top tabelas ──────────────────────────────────────────────────────────
    pdf.section_title("Top Tabelas por Tamanho")
    tables = phase1.get("05_tables") or []
    pdf.table(
        columns=["Schema", "Tabela", "Total", "Índices", "Dead Tuples", "Dead %", "Último Vacuum"],
        rows=[
            [
                r.get("schema_name", ""),
                r.get("table_name", ""),
                r.get("total_size", ""),
                r.get("indexes_size", ""),
                _fmt(r.get("dead_tuples")),
                _fmt(r.get("dead_ratio_pct")),
                str(r.get("last_autovacuum") or "-")[:10],
            ]
            for r in tables
        ],
        col_widths=[0.12, 0.22, 0.10, 0.10, 0.13, 0.09, 0.14],
        max_rows=50,
    )

    # ── Índices ──────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("Índices")
    indexes = phase1.get("06_indexes") or []
    pdf.table(
        columns=["Schema", "Tabela", "Índice", "Tipo", "Tamanho", "Scans", "Válido"],
        rows=[
            [
                r.get("schema_name", ""),
                r.get("table_name", ""),
                r.get("index_name", ""),
                r.get("index_type", ""),
                r.get("index_size", ""),
                _fmt(r.get("idx_scan")),
                "Sim" if r.get("is_valid") else "Não",
            ]
            for r in indexes
        ],
        col_widths=[0.10, 0.18, 0.25, 0.08, 0.10, 0.10, 0.09],
        max_rows=80,
    )

    # ── Bloat (pgstatindex) ──────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("Bloat por Índice (pgstatindex)")
    bloat_rows = [r for r in phase2 if isinstance(r, dict) and not r.get("error")]
    bloat_rows.sort(key=lambda r: float(r.get("bloat_pct") or 0), reverse=True)
    pdf.table(
        columns=["Schema", "Índice", "Tamanho", "Bloat %", "Densidade", "Leaf Pages", "Empty Pages"],
        rows=[
            [
                r.get("schema_name", ""),
                r.get("index_name", ""),
                f"{int((r.get('index_size_bytes') or 0) / 1024 / 1024)} MB",
                _fmt(r.get("bloat_pct")),
                _fmt(r.get("avg_leaf_density")),
                _fmt(r.get("leaf_pages")),
                _fmt(r.get("empty_pages")),
            ]
            for r in bloat_rows
        ],
        col_widths=[0.12, 0.28, 0.10, 0.10, 0.12, 0.14, 0.14],
        max_rows=100,
    )

    # ── Índices não usados ───────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("Índices Não Usados")
    unused = phase1.get("23_unused_indexes") or []
    pdf.table(
        columns=["Schema", "Tabela", "Índice", "Tamanho", "Scans"],
        rows=[
            [
                r.get("schema_name", ""),
                r.get("table_name", ""),
                r.get("index_name", ""),
                r.get("index_size", ""),
                _fmt(r.get("idx_scan")),
            ]
            for r in unused
        ],
        col_widths=[0.12, 0.22, 0.36, 0.15, 0.15],
        max_rows=100,
    )

    # ── Índices duplicados ───────────────────────────────────────────────────
    pdf.section_title("Índices Duplicados")
    dupes = phase1.get("24_duplicate_indexes") or []
    pdf.table(
        columns=["Schema", "Tabela", "Desperdício", "Definição"],
        rows=[
            [
                r.get("schema_name", ""),
                r.get("table_name", ""),
                r.get("total_wasted_size", ""),
                r.get("index_def", ""),
            ]
            for r in dupes
        ],
        col_widths=[0.12, 0.20, 0.15, 0.53],
        max_rows=60,
    )

    # ── Vacuum ───────────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("Status de Vacuum")
    vacuum = phase1.get("10_vacuum") or []
    vacuum_sorted = sorted(vacuum, key=lambda r: float(r.get("dead_tuples") or 0), reverse=True)
    pdf.table(
        columns=["Schema", "Tabela", "Dead Tuples", "Dead %", "Último Autovacuum", "Status"],
        rows=[
            [
                r.get("schema_name", ""),
                r.get("table_name", ""),
                _fmt(r.get("dead_tuples")),
                _fmt(r.get("dead_ratio_pct")),
                str(r.get("last_autovacuum") or "-")[:16],
                r.get("vacuum_status", ""),
            ]
            for r in vacuum_sorted
        ],
        col_widths=[0.12, 0.22, 0.15, 0.10, 0.22, 0.19],
        max_rows=80,
    )

    # ── XID Wraparound ───────────────────────────────────────────────────────
    pdf.section_title("XID Wraparound Risk")
    xid_rows = phase1.get("28_xid") or []
    pdf.table(
        columns=["Schema", "Tabela", "XID Age", "Status", "Tamanho"],
        rows=[
            [
                r.get("schema_name", ""),
                r.get("table_name", ""),
                _fmt(r.get("xid_age")),
                r.get("xid_status", ""),
                r.get("total_size", ""),
            ]
            for r in xid_rows
        ],
        col_widths=[0.12, 0.30, 0.18, 0.22, 0.18],
        max_rows=50,
    )

    # ── Top Queries ──────────────────────────────────────────────────────────
    stmts = phase1.get("13_pg_stat_statements") or []
    if stmts:
        pdf.add_page()
        pdf.section_title("Top Queries (pg_stat_statements)")
        pdf.table(
            columns=["Query", "Calls", "Total ms", "Média ms", "Rows", "Cache Hit %"],
            rows=[
                [
                    r.get("query_snippet", ""),
                    _fmt(r.get("calls")),
                    _fmt(r.get("total_exec_ms")),
                    _fmt(r.get("mean_exec_ms")),
                    _fmt(r.get("rows")),
                    _fmt(r.get("cache_hit_pct")),
                ]
                for r in stmts
            ],
            col_widths=[0.40, 0.10, 0.12, 0.12, 0.12, 0.14],
            max_rows=50,
        )

    # ── Manutenção ───────────────────────────────────────────────────────────
    pdf.add_page()
    pdf.section_title("Scripts de Manutenção Recomendados")

    # Caixa de aviso com fundo amarelo claro
    pdf.set_fill_color(254, 243, 199)  # amber-100
    pdf.set_draw_color(217, 119, 6)    # amber-600
    pdf.set_line_width(0.4)
    warn_y = pdf.get_y()
    pdf.rect(MARGIN, warn_y, CONTENT_W, 10, "FD")
    pdf.set_xy(MARGIN + 3, warn_y + 2)
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_text_color(120, 53, 15)    # amber-900
    pdf.multi_cell(CONTENT_W - 6, 5,
        "ATENCAO: Scripts gerados automaticamente por heuristica. "
        "Revise cada comando antes de executar em producao. "
        "REINDEX CONCURRENTLY pode demorar horas em indices grandes.",
        new_x=XPos.LMARGIN, new_y=YPos.NEXT,
    )
    pdf.set_text_color(*C_WHITE)
    pdf.set_draw_color(*C_BORDER)
    pdf.set_line_width(0.3)
    pdf.ln(3)

    # REINDEX
    pdf.sub_title("REINDEX INDEX CONCURRENTLY")
    recs = phase1.get("21_reindex_recommendation") or []
    bloat_cands = [r for r in bloat_rows if (r.get("bloat_pct") or 0) >= 30]
    reindex_items = []
    for r in recs:
        reindex_items.append({
            "full_name": f"{r.get('schema_name','')}.{r.get('index_name','')}",
            "size": r.get("index_size", "-"),
            "bloat": 0,
            "reason": r.get("recommendation", "inválido/não pronto"),
        })
    for r in bloat_cands:
        name = f"{r.get('schema_name','')}.{r.get('index_name','')}"
        if not any(i["full_name"] == name for i in reindex_items):
            mb = f"{int((r.get('index_size_bytes') or 0) / 1024 / 1024)} MB"
            reindex_items.append({"full_name": name, "size": mb, "bloat": r.get("bloat_pct", 0), "reason": f"bloat {r.get('bloat_pct')}%"})
    reindex_items.sort(key=lambda i: i["bloat"], reverse=True)

    pdf.table(
        columns=["Índice", "Tamanho", "Bloat %", "Motivo"],
        rows=[[i["full_name"], i["size"], _fmt(i["bloat"]), i["reason"]] for i in reindex_items],
        col_widths=[0.48, 0.14, 0.12, 0.26],
    )

    # VACUUM
    pdf.sub_title("VACUUM (ANALYZE)")
    vacuum_items = [
        r for r in vacuum_sorted
        if (r.get("dead_tuples") or 0) > 0
    ][:100]
    pdf.table(
        columns=["Tabela", "Dead Tuples", "Dead %", "Status"],
        rows=[
            [
                f"{r.get('schema_name','')}.{r.get('table_name','')}",
                _fmt(r.get("dead_tuples")),
                _fmt(r.get("dead_ratio_pct")),
                r.get("vacuum_status", ""),
            ]
            for r in vacuum_items
        ],
        col_widths=[0.45, 0.18, 0.12, 0.25],
    )

    # ANALYZE
    pdf.sub_title("ANALYZE")
    analyze_rows = phase1.get("22_analyze_recommendation") or []
    analyze_items = [r for r in analyze_rows if r.get("analyze_status") and r.get("analyze_status") != "OK"]
    pdf.table(
        columns=["Tabela", "Mods sem Analyze", "Mod %", "Status"],
        rows=[
            [
                f"{r.get('schema_name','')}.{r.get('table_name','')}",
                _fmt(r.get("mods_since_analyze")),
                _fmt(r.get("modification_pct")),
                r.get("analyze_status", ""),
            ]
            for r in analyze_items[:100]
        ],
        col_widths=[0.45, 0.20, 0.12, 0.23],
    )

    buf = io.BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def _compute_issues(summary, phase1, phase2):
    issues = []
    s = summary

    invalid = int(s.get("invalid_indexes") or 0)
    if invalid > 0:
        issues.append({"level": "critical", "msg": f"{invalid} indice(s) INVALIDO(s) - queries podem falhar ou degradar performance"})

    try:
        cache = float(s.get("cache_hit_ratio_pct") or 0)
    except (TypeError, ValueError):
        cache = 0
    if 0 < cache < 90:
        issues.append({"level": "critical", "msg": f"Cache hit {cache:.2f}% - muito abaixo de 95%. Considere aumentar shared_buffers"})
    elif 90 <= cache < 95:
        issues.append({"level": "warning", "msg": f"Cache hit {cache:.2f}% - ligeiramente abaixo do ideal (95%). Monitore"})

    deadlocks = int(s.get("deadlocks") or 0)
    if deadlocks > 0:
        issues.append({"level": "critical", "msg": f"{deadlocks} deadlock(s) detectado(s) - revise as transacoes da aplicacao"})

    try:
        xid = float(s.get("max_xid_age") or 0)
    except (TypeError, ValueError):
        xid = 0
    if xid > 1_500_000_000:
        issues.append({"level": "critical", "msg": f"XID Age em {xid/1e9:.1f}B - risco ALTO de wraparound! Execute VACUUM FREEZE urgente"})
    elif xid > 1_000_000_000:
        issues.append({"level": "warning", "msg": f"XID Age em {xid/1e9:.1f}B - risco moderado de wraparound. Planeje VACUUM FREEZE"})

    arch = int(s.get("archive_failures") or 0)
    if arch > 0:
        issues.append({"level": "critical", "msg": f"{arch} falha(s) no archive WAL - risco de perda de dados e PITR comprometido"})

    slots = int(s.get("inactive_replication_slots") or 0)
    if slots > 0:
        issues.append({"level": "critical", "msg": f"{slots} replication slot(s) inativo(s) - WAL acumulando, risco de disco cheio"})

    bloat_rows = [r for r in phase2 if isinstance(r, dict) and not r.get("error")]
    high = [r for r in bloat_rows if (r.get("bloat_pct") or 0) >= 50]
    mod  = [r for r in bloat_rows if 30 <= (r.get("bloat_pct") or 0) < 50]
    if high:
        issues.append({"level": "critical", "msg": f"{len(high)} indice(s) com bloat >= 50% - REINDEX CONCURRENTLY recomendado"})
    elif mod:
        issues.append({"level": "warning", "msg": f"{len(mod)} indice(s) com bloat >= 30% - considere REINDEX em janela de manutencao"})

    tables = (phase1.get("05_tables") or [])
    dead_tables = [r for r in tables if (r.get("dead_tuples") or 0) > 100_000]
    if dead_tables:
        issues.append({"level": "warning", "msg": f"{len(dead_tables)} tabela(s) com mais de 100k dead tuples - execute VACUUM ANALYZE"})

    never = int(s.get("tables_never_analyzed") or 0)
    if never > 0:
        issues.append({"level": "warning", "msg": f"{never} tabela(s) NUNCA foram analisadas - planner cego para essas tabelas"})

    unused = int(s.get("unused_indexes") or 0)
    if unused > 20:
        issues.append({"level": "warning", "msg": f"{unused} indices sem uso detectados - consomem espaco e tornam writes mais lentos"})

    return issues
