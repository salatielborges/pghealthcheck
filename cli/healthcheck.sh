#!/usr/bin/env bash
# healthcheck.sh — PostgreSQL Healthcheck CLI
# Uso: ./healthcheck.sh [--phase 1|2|3|all] [--help]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SQL_DIR="$(dirname "$SCRIPT_DIR")/backend/sql"

# Carregar configuração
if [[ -f "$SCRIPT_DIR/config.sh" ]]; then
    source "$SCRIPT_DIR/config.sh"
else
    echo "ERRO: config.sh não encontrado. Copie config.sh.example para config.sh e preencha os dados."
    exit 1
fi

PHASE="${1:-all}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUT="$OUTPUT_DIR/${TIMESTAMP}"
mkdir -p "$OUT"

PSQL="psql -h $PGHOST -p $PGPORT -U $PGUSER -d $PGDATABASE -X -A -F, --no-psqlrc"

# ── Funções ──────────────────────────────────────────────────────────────────
log()  { echo "[$(date '+%H:%M:%S')] $*"; }
warn() { echo "[$(date '+%H:%M:%S')] WARN: $*" >&2; }

run_sql() {
    local script="$1"
    local outfile="$2"
    local params="${3:-}"

    local sql
    sql=$(cat "$SQL_DIR/$script")

    # Substituir placeholders
    sql="${sql//:top_n/$TOP_N}"
    sql="${sql//:dead_tuple_threshold/$DEAD_TUPLE_THRESHOLD}"
    sql="${sql//:seq_scan_min/$SEQ_SCAN_MIN}"
    local unused_bytes=$(( UNUSED_INDEX_MIN_SIZE_MB * 1024 * 1024 ))
    sql="${sql//:unused_index_min_size_bytes/$unused_bytes}"

    echo "$sql" | $PSQL > "$outfile" 2>&1 || warn "Script $script falhou"
}

# ── Fase 1: Inventário rápido ─────────────────────────────────────────────────
phase1() {
    log "=== FASE 1: Inventário rápido ==="
    local scripts=(
        01_inventory 02_config 03_extensions 04_database 05_tables 06_indexes
        09_bloat 10_vacuum 11_autovacuum 12_statistics 13_pg_stat_statements
        14_checkpoint 15_wal 16_archive 17_backup 18_locks 19_wait_events
        20_replication 21_reindex_recommendation 22_analyze_recommendation
        23_unused_indexes 24_duplicate_indexes 25_missing_indexes
        26_partitioning 27_toast 28_xid 29_multixact 30_report
    )
    local total="${#scripts[@]}"
    local done=0
    for s in "${scripts[@]}"; do
        done=$((done + 1))
        log "[$done/$total] $s"
        run_sql "${s}.sql" "$OUT/${s}.csv"
    done
    log "Fase 1 concluída. Arquivos em: $OUT"
}

# ── Fase 2: pgstatindex nos grandes ──────────────────────────────────────────
phase2() {
    log "=== FASE 2: pgstatindex (índices > ${PGSTATINDEX_MIN_SIZE_MB} MB) ==="

    # Verificar extensão
    HAS_EXT=$($PSQL -t -c "SELECT count(*) FROM pg_extension WHERE extname='pgstattuple'")
    if [[ "${HAS_EXT// /}" == "0" ]]; then
        warn "Extensão pgstattuple não instalada. Pulando fase 2."
        return
    fi

    local min_bytes=$(( PGSTATINDEX_MIN_SIZE_MB * 1024 * 1024 ))
    local idx_list
    idx_list=$($PSQL -t -c "
        SELECT n.nspname || '.' || i.relname
        FROM pg_index ix
        JOIN pg_class i ON i.oid = ix.indexrelid
        JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_am am ON am.oid = i.relam
        WHERE n.nspname NOT IN ('pg_catalog','information_schema','pg_toast')
          AND ix.indisvalid AND am.amname = 'btree'
          AND pg_relation_size(i.oid) >= $min_bytes
        ORDER BY pg_relation_size(i.oid) DESC
    ")

    echo "schema,index_name,version,tree_level,index_size,root_block_no,internal_pages,leaf_pages,empty_pages,deleted_pages,avg_leaf_density,leaf_fragmentation" > "$OUT/07_pgstatindex.csv"

    local total
    total=$(echo "$idx_list" | wc -l)
    local done=0
    while IFS= read -r idx; do
        idx="${idx// /}"
        [[ -z "$idx" ]] && continue
        done=$((done + 1))
        log "[$done/$total] pgstatindex($idx)"
        $PSQL -t -c "SELECT * FROM pgstatindex('$idx')" >> "$OUT/07_pgstatindex.csv" 2>&1 || warn "Falhou: $idx"
    done <<< "$idx_list"

    log "Fase 2 concluída."
}

# ── Fase 3: pgstattuple ───────────────────────────────────────────────────────
phase3() {
    log "=== FASE 3: pgstattuple (top $PGSTATTUPLE_TOP_N tabelas por dead tuples) ==="

    local tbl_list
    tbl_list=$($PSQL -t -c "
        SELECT schemaname || '.' || relname
        FROM pg_stat_user_tables
        WHERE n_live_tup > 0
        ORDER BY n_dead_tup DESC
        LIMIT $PGSTATTUPLE_TOP_N
    ")

    echo "table_name,table_len,tuple_count,tuple_len,tuple_percent,dead_tuple_count,dead_tuple_len,dead_tuple_percent,free_space,free_percent" > "$OUT/08_pgstattuple.csv"

    local total
    total=$(echo "$tbl_list" | wc -l)
    local done=0
    while IFS= read -r tbl; do
        tbl="${tbl// /}"
        [[ -z "$tbl" ]] && continue
        done=$((done + 1))
        log "[$done/$total] pgstattuple($tbl)"
        $PSQL -t -c "SELECT '$tbl', * FROM pgstattuple('$tbl')" >> "$OUT/08_pgstattuple.csv" 2>&1 || warn "Falhou: $tbl"
    done <<< "$tbl_list"

    log "Fase 3 concluída."
}

# ── Gerar scripts de manutenção ───────────────────────────────────────────────
generate_scripts() {
    log "=== Gerando scripts de manutenção ==="

    # reindex.sql — índices inválidos
    echo "-- reindex.sql — Gerado por healthcheck.sh em $(date)" > "$OUT/reindex.sql"
    $PSQL -t -c "
        SELECT 'REINDEX INDEX CONCURRENTLY \"' || n.nspname || '\".\"' || i.relname || '\"; -- INVALID'
        FROM pg_index ix
        JOIN pg_class i ON i.oid = ix.indexrelid
        JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE NOT ix.indisvalid
          AND n.nspname NOT IN ('pg_catalog','information_schema')
        ORDER BY pg_relation_size(i.oid) DESC
    " >> "$OUT/reindex.sql"

    # vacuum.sql — tabelas com muitos dead tuples
    echo "-- vacuum.sql — Gerado por healthcheck.sh em $(date)" > "$OUT/vacuum.sql"
    $PSQL -t -c "
        SELECT 'VACUUM (ANALYZE, VERBOSE) \"' || schemaname || '\".\"' || relname || '\"; -- dead_tuples=' || n_dead_tup
        FROM pg_stat_user_tables
        WHERE n_dead_tup >= $DEAD_TUPLE_THRESHOLD
        ORDER BY n_dead_tup DESC
    " >> "$OUT/vacuum.sql"

    # analyze.sql
    echo "-- analyze.sql — Gerado por healthcheck.sh em $(date)" > "$OUT/analyze.sql"
    $PSQL -t -c "
        SELECT 'ANALYZE \"' || schemaname || '\".\"' || relname || '\"; -- mods=' || n_mod_since_analyze
        FROM pg_stat_user_tables
        WHERE n_mod_since_analyze > $DEAD_TUPLE_THRESHOLD
        ORDER BY n_mod_since_analyze DESC
    " >> "$OUT/analyze.sql"

    log "Scripts gerados em $OUT/"
}

# ── Main ──────────────────────────────────────────────────────────────────────
case "$PHASE" in
    --phase\ 1|1) phase1 ;;
    --phase\ 2|2) phase2 ;;
    --phase\ 3|3) phase3 ;;
    all|*)
        phase1
        phase2
        phase3
        generate_scripts
        log "=== CONCLUÍDO. Outputs em: $OUT ==="
        ;;
esac
