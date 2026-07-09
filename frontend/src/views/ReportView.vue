<template>
  <div class="p-6 max-w-7xl mx-auto">
    <div v-if="loading" class="text-center py-16 text-slate-400">Carregando relatório...</div>

    <div v-else-if="report">
      <!-- Cabeçalho -->
      <div class="mb-6 flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 class="text-2xl font-bold text-white">
            Relatório — <span class="text-blue-400">{{ report.database }}</span>
          </h1>
          <p class="text-slate-400 text-sm mt-1">
            {{ report.host }} &nbsp;|&nbsp; {{ formatDate(report.finished_at) }}
          </p>
        </div>
        <div class="flex gap-2 flex-wrap print-hide">
          <button @click="downloadPdf" :disabled="generatingPdf" class="btn btn-ghost text-xs">
            {{ generatingPdf ? '⏳ Gerando PDF...' : '📄 PDF Completo' }}
          </button>
          <button @click="printReport" class="btn btn-ghost text-xs">🖨️ Imprimir tela</button>
          <button @click="openHtml" class="btn btn-ghost text-xs">📄 HTML Offline</button>
          <button @click="download('csv', `report_${auditId.slice(0,8)}.csv`, 'text/csv')" class="btn btn-ghost text-xs">📊 CSV</button>
          <button @click="download('reindex.sql', 'reindex.sql', 'text/plain')" class="btn btn-ghost text-xs">🔧 reindex.sql</button>
          <button @click="download('vacuum.sql', 'vacuum.sql', 'text/plain')" class="btn btn-ghost text-xs">🧹 vacuum.sql</button>
          <button @click="download('analyze.sql', 'analyze.sql', 'text/plain')" class="btn btn-ghost text-xs">📈 analyze.sql</button>
        </div>
      </div>

      <!-- Cards de sumário -->
      <div class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 mb-6">
        <SummaryCard label="Tamanho DB" :value="summary.db_size || '—'" />
        <SummaryCard label="Tabelas" :value="summary.total_tables" />
        <SummaryCard label="Índices" :value="summary.total_indexes" />
        <SummaryCard label="Inválidos" :value="summary.invalid_indexes" :danger="summary.invalid_indexes > 0" />
        <SummaryCard label="Não usados" :value="summary.unused_indexes" :warn="summary.unused_indexes > 10" />
        <SummaryCard label="Cache Hit" :value="summary.cache_hit_ratio_pct ? summary.cache_hit_ratio_pct + '%' : '—'" :ok="summary.cache_hit_ratio_pct >= 95" />
        <SummaryCard label="Dead Tuples" :value="fmtNum(summary.total_dead_tuples)" :warn="summary.total_dead_tuples > 1000000" />
        <SummaryCard label="Deadlocks" :value="summary.deadlocks" :danger="summary.deadlocks > 0" />
        <SummaryCard label="Max XID Age" :value="fmtNum(summary.max_xid_age)" :danger="summary.max_xid_age > 1500000000" />
        <SummaryCard label="Archive Falhas" :value="summary.archive_failures" :danger="summary.archive_failures > 0" />
        <SummaryCard label="Repl. Slots Inativos" :value="summary.inactive_replication_slots" :warn="summary.inactive_replication_slots > 0" />
        <SummaryCard label="Nunca Analisadas" :value="summary.tables_never_analyzed" :warn="summary.tables_never_analyzed > 0" />
      </div>

      <!-- Diagnóstico de saúde -->
      <div class="mb-6 rounded-xl border p-4"
        :class="{
          'border-red-700 bg-red-950/40': healthStatus === 'critical',
          'border-yellow-700 bg-yellow-950/30': healthStatus === 'warning',
          'border-emerald-700 bg-emerald-950/30': healthStatus === 'healthy',
        }">
        <div class="flex items-center gap-3 mb-3">
          <span class="text-2xl">{{ healthIcon }}</span>
          <div>
            <div class="font-bold text-white text-base">{{ healthLabel }}</div>
            <div class="text-xs text-slate-400">Diagnóstico automático baseado nos dados coletados</div>
          </div>
          <button
            @click="activeTab = 'maintenance'"
            v-if="healthStatus !== 'healthy'"
            class="ml-auto btn btn-ghost text-xs"
          >Ver Manutenção →</button>
        </div>

        <div v-if="healthIssues.length === 0" class="text-emerald-400 text-sm">
          ✓ Nenhum problema crítico detectado. Banco em boas condições.
        </div>
        <ul v-else class="space-y-1.5">
          <li v-for="issue in healthIssues" :key="issue.msg"
            class="flex items-start gap-2 text-sm">
            <span class="shrink-0 mt-0.5">
              <span v-if="issue.level === 'critical'" class="text-red-400">●</span>
              <span v-else class="text-yellow-400">●</span>
            </span>
            <span :class="issue.level === 'critical' ? 'text-red-300' : 'text-yellow-300'">
              {{ issue.msg }}
            </span>
            <button v-if="issue.tab"
              @click="activeTab = issue.tab"
              class="ml-auto shrink-0 text-xs text-slate-400 hover:text-white underline underline-offset-2">
              Ver →
            </button>
          </li>
        </ul>
      </div>

      <!-- Abas -->
      <div class="flex gap-1 mb-4 flex-wrap">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          @click="activeTab = tab.key"
          :class="activeTab === tab.key ? 'bg-blue-600 text-white' : 'bg-slate-800 text-slate-400 hover:bg-slate-700'"
          class="px-4 py-2 rounded-lg text-sm font-medium transition-colors"
        >
          {{ tab.label }}
        </button>
      </div>

      <!-- Conteúdo das abas -->
      <div class="card">

        <!-- Gráficos -->
        <div v-if="activeTab === 'charts'" class="space-y-8">

          <!-- Bloat por índice -->
          <div class="bg-slate-900 rounded-lg p-4">
            <ChartBar
              title="Top 20 Índices por Bloat % (pgstatindex)"
              :labels="chartBloatLabels"
              :datasets="chartBloatDatasets"
              :horizontal="true"
            />
          </div>

          <!-- Dead tuples por tabela -->
          <div class="bg-slate-900 rounded-lg p-4">
            <ChartBar
              title="Top 15 Tabelas por Dead Tuples"
              :labels="chartDeadLabels"
              :datasets="chartDeadDatasets"
            />
          </div>

          <!-- Distribuição de tamanho -->
          <div class="bg-slate-900 rounded-lg p-4">
            <ChartBar
              title="Top 15 Tabelas por Tamanho Total (GB)"
              :labels="chartSizeLabels"
              :datasets="chartSizeDatasets"
              :height="260"
            />
          </div>

          <!-- Distribuição geral (donut) -->
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div class="bg-slate-900 rounded-lg p-4">
              <ChartDonut
                title="Distribuição: Cache Hit vs Miss"
                :labels="['Cache Hit', 'Cache Miss']"
                :datasets="[{ data: [summary.cache_hit_ratio_pct || 0, Math.max(0, 100 - (summary.cache_hit_ratio_pct || 0))] }]"
                :colors="['#10b981', '#ef4444']"
              />
            </div>
            <div class="bg-slate-900 rounded-lg p-4">
              <ChartDonut
                title="Índices: Usados vs Não Usados"
                :labels="['Usados', 'Não Usados']"
                :datasets="[{ data: [Math.max(0, (summary.total_indexes || 0) - (summary.unused_indexes || 0)), summary.unused_indexes || 0] }]"
                :colors="['#3b82f6', '#f59e0b']"
              />
            </div>
          </div>
        </div>

        <!-- Tabelas -->
        <DataTable v-else-if="activeTab === 'tables'"
          :rows="result?.phase1?.['05_tables'] || []"
          :columns="tableColumns" title="Top Tabelas por Tamanho" />

        <!-- Índices -->
        <DataTable v-else-if="activeTab === 'indexes'"
          :rows="result?.phase1?.['06_indexes'] || []"
          :columns="indexColumns" title="Todos os Índices" />

        <!-- Bloat -->
        <DataTable v-else-if="activeTab === 'bloat'"
          :rows="(result?.phase2 || []).filter(r => !r.error)"
          :columns="bloatColumns" title="pgstatindex — Bloat por Índice" />

        <!-- Não usados -->
        <DataTable v-else-if="activeTab === 'unused'"
          :rows="result?.phase1?.['23_unused_indexes'] || []"
          :columns="unusedColumns" title="Índices Não Usados" />

        <!-- Duplicados -->
        <DataTable v-else-if="activeTab === 'duplicate'"
          :rows="result?.phase1?.['24_duplicate_indexes'] || []"
          :columns="dupColumns" title="Índices Duplicados" />

        <!-- Vacuum -->
        <DataTable v-else-if="activeTab === 'vacuum'"
          :rows="result?.phase1?.['10_vacuum'] || []"
          :columns="vacuumColumns" title="Status de Vacuum" />

        <!-- XID -->
        <DataTable v-else-if="activeTab === 'xid'"
          :rows="result?.phase1?.['28_xid'] || []"
          :columns="xidColumns" title="XID Wraparound Risk" />

        <!-- Queries -->
        <DataTable v-else-if="activeTab === 'statements'"
          :rows="result?.phase1?.['13_pg_stat_statements'] || []"
          :columns="stmtColumns" title="Top Queries (pg_stat_statements)" />

        <!-- Manutenção -->
        <div v-else-if="activeTab === 'maintenance'">
          <h2 class="font-semibold text-white mb-1">Manutenção</h2>
          <p class="text-slate-400 text-xs mb-5">
            Scripts gerados com base na auditoria. Revise e execute com cuidado — tudo é somente leitura até você rodar os comandos abaixo.
          </p>

          <!-- REINDEX -->
          <div class="mb-6">
            <div class="flex items-center justify-between mb-3">
              <div>
                <h3 class="font-semibold text-white">🔧 REINDEX</h3>
                <p class="text-xs text-slate-400 mt-0.5">Índices com bloat alto ou inválidos — usa CONCURRENTLY (sem lock exclusivo)</p>
              </div>
              <button @click="download('reindex.sql', 'reindex.sql', 'text/plain')" class="btn btn-ghost text-xs">⬇ Baixar reindex.sql</button>
            </div>
            <div v-if="reindexItems.length === 0" class="text-slate-500 text-sm italic py-4 text-center border border-slate-700 rounded-lg">
              Nenhum índice crítico encontrado
            </div>
            <div v-else class="border border-slate-700 rounded-lg overflow-hidden">
              <div class="bg-slate-900 px-3 py-2 text-xs text-slate-400 font-semibold grid grid-cols-12 gap-2">
                <span class="col-span-5">Índice</span>
                <span class="col-span-2">Tamanho</span>
                <span class="col-span-2">Bloat %</span>
                <span class="col-span-3">Motivo</span>
              </div>
              <div v-for="(item, i) in reindexItems" :key="i"
                   class="border-t border-slate-800 px-3 py-2.5 grid grid-cols-12 gap-2 items-center hover:bg-slate-700/30 text-sm">
                <span class="col-span-5 font-mono text-xs text-slate-200 truncate" :title="item.full_name">{{ item.full_name }}</span>
                <span class="col-span-2 text-slate-400 text-xs">{{ item.size }}</span>
                <span class="col-span-2">
                  <span :class="item.bloat >= 50 ? 'badge-red' : item.bloat >= 30 ? 'badge-yellow' : 'badge-gray'" class="badge text-xs">
                    {{ item.bloat > 0 ? item.bloat + '%' : '—' }}
                  </span>
                </span>
                <span class="col-span-3 text-xs text-slate-400">{{ item.reason }}</span>
              </div>
            </div>
          </div>

          <!-- VACUUM -->
          <div class="mb-6">
            <div class="flex items-center justify-between mb-3">
              <div>
                <h3 class="font-semibold text-white">🧹 VACUUM</h3>
                <p class="text-xs text-slate-400 mt-0.5">Tabelas com dead tuples acima do threshold — execute em janela de baixo uso</p>
              </div>
              <button @click="download('vacuum.sql', 'vacuum.sql', 'text/plain')" class="btn btn-ghost text-xs">⬇ Baixar vacuum.sql</button>
            </div>
            <div v-if="vacuumItems.length === 0" class="text-slate-500 text-sm italic py-4 text-center border border-slate-700 rounded-lg">
              Nenhuma tabela com dead tuples acima do threshold
            </div>
            <div v-else class="border border-slate-700 rounded-lg overflow-hidden">
              <div class="bg-slate-900 px-3 py-2 text-xs text-slate-400 font-semibold grid grid-cols-12 gap-2">
                <span class="col-span-5">Tabela</span>
                <span class="col-span-3">Dead Tuples</span>
                <span class="col-span-2">Dead %</span>
                <span class="col-span-2">Status</span>
              </div>
              <div v-for="(item, i) in vacuumItems" :key="i"
                   class="border-t border-slate-800 px-3 py-2.5 grid grid-cols-12 gap-2 items-center hover:bg-slate-700/30 text-sm">
                <span class="col-span-5 font-mono text-xs text-slate-200 truncate" :title="item.full_name">{{ item.full_name }}</span>
                <span class="col-span-3 text-slate-300 text-xs">{{ fmtNum(item.dead_tuples) }}</span>
                <span class="col-span-2">
                  <span :class="item.dead_pct >= 20 ? 'badge-red' : item.dead_pct >= 10 ? 'badge-yellow' : 'badge-gray'" class="badge text-xs">
                    {{ item.dead_pct }}%
                  </span>
                </span>
                <span class="col-span-2">
                  <span :class="statusBadge(item.status)" class="badge text-xs">{{ item.status }}</span>
                </span>
              </div>
            </div>
          </div>

          <!-- ANALYZE -->
          <div class="mb-2">
            <div class="flex items-center justify-between mb-3">
              <div>
                <h3 class="font-semibold text-white">📈 ANALYZE</h3>
                <p class="text-xs text-slate-400 mt-0.5">Tabelas com estatísticas desatualizadas — o planner pode escolher planos ruins sem isso</p>
              </div>
              <button @click="download('analyze.sql', 'analyze.sql', 'text/plain')" class="btn btn-ghost text-xs">⬇ Baixar analyze.sql</button>
            </div>
            <div v-if="analyzeItems.length === 0" class="text-slate-500 text-sm italic py-4 text-center border border-slate-700 rounded-lg">
              Nenhuma tabela necessitando ANALYZE urgente
            </div>
            <div v-else class="border border-slate-700 rounded-lg overflow-hidden">
              <div class="bg-slate-900 px-3 py-2 text-xs text-slate-400 font-semibold grid grid-cols-12 gap-2">
                <span class="col-span-5">Tabela</span>
                <span class="col-span-3">Mods sem Analyze</span>
                <span class="col-span-2">Mod %</span>
                <span class="col-span-2">Status</span>
              </div>
              <div v-for="(item, i) in analyzeItems" :key="i"
                   class="border-t border-slate-800 px-3 py-2.5 grid grid-cols-12 gap-2 items-center hover:bg-slate-700/30 text-sm">
                <span class="col-span-5 font-mono text-xs text-slate-200 truncate" :title="item.full_name">{{ item.full_name }}</span>
                <span class="col-span-3 text-slate-300 text-xs">{{ fmtNum(item.mods) }}</span>
                <span class="col-span-2">
                  <span :class="item.mod_pct >= 50 ? 'badge-red' : item.mod_pct >= 20 ? 'badge-yellow' : 'badge-gray'" class="badge text-xs">
                    {{ item.mod_pct }}%
                  </span>
                </span>
                <span class="col-span-2">
                  <span :class="statusBadge(item.status)" class="badge text-xs">{{ item.status }}</span>
                </span>
              </div>
            </div>
          </div>

          <div class="mt-6 p-3 bg-yellow-950/40 border border-yellow-800 rounded-lg text-yellow-300 text-xs">
            ⚠️ <strong>Atenção:</strong> Os scripts acima são gerados automaticamente. Revise cada comando antes de executar em produção.
            REINDEX INDEX CONCURRENTLY pode demorar horas em índices grandes.
          </div>
        </div>

      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api.js'
import SummaryCard from '../components/SummaryCard.vue'
import DataTable from '../components/DataTable.vue'
import ChartBar from '../components/ChartBar.vue'
import ChartDonut from '../components/ChartDonut.vue'

const route = useRoute()
const auditId = route.params.id
const loading = ref(true)
const report = ref(null)
const result = ref(null)
const generatingPdf = ref(false)

const activeTab = ref('charts')

const tabs = [
  { key: 'charts',      label: '📈 Gráficos' },
  { key: 'tables',      label: '📋 Tabelas' },
  { key: 'indexes',     label: '🗂️ Índices' },
  { key: 'bloat',       label: '📊 Bloat' },
  { key: 'unused',      label: '🚫 Não Usados' },
  { key: 'duplicate',   label: '♻️ Duplicados' },
  { key: 'vacuum',      label: '🧹 Vacuum' },
  { key: 'xid',         label: '⚠️ XID Age' },
  { key: 'statements',  label: '🔍 Queries' },
  { key: 'maintenance', label: '🔧 Manutenção' },
]

function _pick(a, b) { return (a != null) ? a : b }

// summary vem do report.json; se ausente ou vazio, reconstrói a partir do 30_report (phase1)
const summary = computed(() => {
  const s = result.value && result.value.summary ? result.value.summary : {}

  // Se os campos principais já vieram preenchidos, usa direto
  if (s.total_tables || s.db_size) return s

  // Fallback: ler do phase1["30_report"]
  const r30 = result.value && result.value.phase1 && result.value.phase1['30_report']
  const row = Array.isArray(r30) && r30.length > 0 ? r30[0] : {}

  const tables = (result.value && result.value.phase1 && result.value.phase1['05_tables']) || []
  const totalDeadTuples = tables.reduce(function(acc, t) { return acc + (Number(t && t.dead_tuples) || 0) }, 0)

  return {
    db_size: row.db_size || s.db_size,
    total_tables: _pick(row.total_tables, s.total_tables),
    total_indexes: _pick(row.total_indexes, s.total_indexes),
    invalid_indexes: _pick(row.invalid_indexes, s.invalid_indexes),
    unused_indexes: _pick(row.unused_indexes, s.unused_indexes),
    cache_hit_ratio_pct: _pick(row.cache_hit_ratio_pct, s.cache_hit_ratio_pct),
    total_dead_tuples: _pick(row.total_dead_tuples, totalDeadTuples || s.total_dead_tuples),
    deadlocks: _pick(row.deadlocks, s.deadlocks),
    max_xid_age: _pick(row.max_xid_age, s.max_xid_age),
    archive_failures: _pick(row.archive_failures, s.archive_failures),
    inactive_replication_slots: _pick(row.inactive_replication_slots, s.inactive_replication_slots),
    tables_never_analyzed: _pick(row.tables_never_analyzed, s.tables_never_analyzed),
    pg_version: _pick(row.pg_version, s.pg_version),
  }
})

// ── Diagnóstico de saúde ─────────────────────────────────────────────────────

const healthIssues = computed(() => {
  const s = summary.value
  const p1 = result.value?.phase1 || {}
  const p2 = result.value?.phase2 || []
  const issues = []

  // Índices inválidos — sempre crítico
  const invalidIdx = Number(s.invalid_indexes) || 0
  if (invalidIdx > 0)
    issues.push({ level: 'critical', msg: `${invalidIdx} índice(s) INVÁLIDO(s) — queries podem falhar ou degradar performance`, tab: 'maintenance' })

  // Cache hit baixo
  const cacheHit = Number(s.cache_hit_ratio_pct) || 0
  if (cacheHit > 0 && cacheHit < 90)
    issues.push({ level: 'critical', msg: `Cache hit ${cacheHit}% — muito abaixo de 95%. Considere aumentar shared_buffers`, tab: 'indexes' })
  else if (cacheHit >= 90 && cacheHit < 95)
    issues.push({ level: 'warning', msg: `Cache hit ${cacheHit}% — ligeiramente abaixo do ideal (95%). Monitore`, tab: 'indexes' })

  // Deadlocks
  const deadlocks = Number(s.deadlocks) || 0
  if (deadlocks > 0)
    issues.push({ level: 'critical', msg: `${deadlocks} deadlock(s) detectado(s) — revise as transações da aplicação`, tab: 'statements' })

  // XID wraparound
  const maxXid = Number(s.max_xid_age) || 0
  if (maxXid > 1_500_000_000)
    issues.push({ level: 'critical', msg: `XID Age em ${(maxXid / 1e9).toFixed(1)}B — risco ALTO de wraparound! Execute VACUUM FREEZE urgente`, tab: 'xid' })
  else if (maxXid > 1_000_000_000)
    issues.push({ level: 'warning', msg: `XID Age em ${(maxXid / 1e9).toFixed(1)}B — risco moderado de wraparound. Planeje VACUUM FREEZE`, tab: 'xid' })

  // Archive failures
  const archiveFails = Number(s.archive_failures) || 0
  if (archiveFails > 0)
    issues.push({ level: 'critical', msg: `${archiveFails} falha(s) no archive WAL — risco de perda de dados e PITR comprometido`, tab: null })

  // Replication slots inativos
  const inactiveSlots = Number(s.inactive_replication_slots) || 0
  if (inactiveSlots > 0)
    issues.push({ level: 'critical', msg: `${inactiveSlots} replication slot(s) inativo(s) — WAL acumulando, risco de disco cheio`, tab: null })

  // Índices com bloat alto (fase 2)
  const highBloat = p2.filter(r => r && !r.error && (r.bloat_pct || 0) >= 50)
  if (highBloat.length > 0)
    issues.push({ level: 'critical', msg: `${highBloat.length} índice(s) com bloat ≥ 50% — REINDEX CONCURRENTLY recomendado`, tab: 'maintenance' })
  else {
    const modBloat = p2.filter(r => r && !r.error && (r.bloat_pct || 0) >= 30)
    if (modBloat.length > 0)
      issues.push({ level: 'warning', msg: `${modBloat.length} índice(s) com bloat ≥ 30% — considere REINDEX em janela de manutenção`, tab: 'bloat' })
  }

  // Tabelas com muitos dead tuples
  const tables = p1['05_tables'] || []
  const deadTables = tables.filter(r => r && (r.dead_tuples || 0) > 100_000)
  if (deadTables.length > 0)
    issues.push({ level: 'warning', msg: `${deadTables.length} tabela(s) com mais de 100k dead tuples — execute VACUUM ANALYZE`, tab: 'maintenance' })

  // Tabelas nunca analisadas
  const neverAnalyzed = Number(s.tables_never_analyzed) || 0
  if (neverAnalyzed > 0)
    issues.push({ level: 'warning', msg: `${neverAnalyzed} tabela(s) NUNCA foram analisadas pelo ANALYZE — planner cego para essas tabelas`, tab: 'maintenance' })

  // Índices não usados em excesso
  const unused = Number(s.unused_indexes) || 0
  if (unused > 20)
    issues.push({ level: 'warning', msg: `${unused} índices sem uso detectados — consomem espaço e tornam writes mais lentos`, tab: 'unused' })

  // Tabelas sem autovacuum
  const autovacConf = p1['11_autovacuum'] || []
  const autovacDisabled = autovacConf.filter(r => r && r.autovacuum_enabled === false)
  if (autovacDisabled.length > 0)
    issues.push({ level: 'warning', msg: `${autovacDisabled.length} tabela(s) com autovacuum desabilitado manualmente`, tab: 'vacuum' })

  return issues
})

const healthStatus = computed(() => {
  if (healthIssues.value.some(i => i.level === 'critical')) return 'critical'
  if (healthIssues.value.some(i => i.level === 'warning')) return 'warning'
  return 'healthy'
})

const healthIcon = computed(() => ({ critical: '🚨', warning: '⚠️', healthy: '✅' }[healthStatus.value]))

const healthLabel = computed(() => ({
  critical: 'Banco precisa de atenção URGENTE',
  warning: 'Banco com pontos de melhoria',
  healthy: 'Banco saudável',
}[healthStatus.value]))

// Dados para aba Manutenção — derivados dos resultados da auditoria
const reindexItems = computed(() => {
  const recs = result.value?.phase1?.['21_reindex_recommendation'] || []
  const bloat = (result.value?.phase2 || []).filter(r => !r.error && (r.bloat_pct || 0) >= 30)

  const items = []

  // Índices inválidos / não prontos
  for (const r of recs) {
    if (!r || typeof r !== 'object') continue
    items.push({
      full_name: `${r.schema_name}.${r.index_name}`,
      size: r.index_size || '—',
      bloat: 0,
      reason: r.recommendation || '—',
    })
  }

  // Índices com bloat (fase 2)
  for (const r of bloat) {
    const already = items.find(i => i.full_name === `${r.schema_name}.${r.index_name}`)
    if (already) { already.bloat = r.bloat_pct; continue }
    const mb = r.index_size_bytes ? Math.round(r.index_size_bytes / 1024 / 1024) + ' MB' : '—'
    items.push({
      full_name: `${r.schema_name}.${r.index_name}`,
      size: mb,
      bloat: r.bloat_pct || 0,
      reason: `bloat ${r.bloat_pct}%`,
    })
  }

  return items.sort((a, b) => b.bloat - a.bloat)
})

const vacuumItems = computed(() => {
  const rows = result.value?.phase1?.['10_vacuum'] || []
  return rows
    .filter(r => r && (r.dead_tuples || 0) > 0)
    .map(r => ({
      full_name: `${r.schema_name}.${r.table_name}`,
      dead_tuples: r.dead_tuples,
      dead_pct: r.dead_ratio_pct || 0,
      status: r.vacuum_status || '—',
    }))
    .sort((a, b) => b.dead_tuples - a.dead_tuples)
    .slice(0, 100)
})

const analyzeItems = computed(() => {
  const rows = result.value?.phase1?.['22_analyze_recommendation'] || []
  return rows
    .filter(r => r && r.analyze_status && r.analyze_status !== 'OK')
    .map(r => ({
      full_name: `${r.schema_name}.${r.table_name}`,
      mods: r.mods_since_analyze || 0,
      mod_pct: r.modification_pct || 0,
      status: r.analyze_status || '—',
    }))
    .sort((a, b) => b.mods - a.mods)
    .slice(0, 100)
})

function statusBadge(s) {
  if (!s) return 'badge-gray'
  const v = s.toUpperCase()
  if (v.includes('CRITICAL') || v.includes('NEVER') || v.includes('INVALID')) return 'badge-red'
  if (v.includes('OVERDUE') || v.includes('WARNING')) return 'badge-yellow'
  if (v === 'OK') return 'badge-green'
  return 'badge-gray'
}

// ── Gráficos ────────────────────────────────────────────────────────────────

// Bloat por índice (fase 2) — top 20 horizontal
const chartBloatLabels = computed(() => {
  const rows = (result.value?.phase2 || [])
    .filter(r => r && !r.error && (r.bloat_pct || 0) > 0)
    .sort((a, b) => b.bloat_pct - a.bloat_pct)
    .slice(0, 20)
  return rows.map(r => r.index_name || '?')
})
const chartBloatDatasets = computed(() => {
  const rows = (result.value?.phase2 || [])
    .filter(r => r && !r.error && (r.bloat_pct || 0) > 0)
    .sort((a, b) => b.bloat_pct - a.bloat_pct)
    .slice(0, 20)
  return [{
    label: 'Bloat %',
    data: rows.map(r => r.bloat_pct || 0),
    backgroundColor: rows.map(r =>
      r.bloat_pct >= 50 ? '#ef4444' : r.bloat_pct >= 30 ? '#f59e0b' : '#3b82f6'
    ),
    borderRadius: 4,
  }]
})

// Dead tuples por tabela — top 15
const chartDeadLabels = computed(() => {
  const rows = (result.value?.phase1?.['05_tables'] || [])
    .filter(r => r && (r.dead_tuples || 0) > 0)
    .sort((a, b) => b.dead_tuples - a.dead_tuples)
    .slice(0, 15)
  return rows.map(r => r.table_name || '?')
})
const chartDeadDatasets = computed(() => {
  const rows = (result.value?.phase1?.['05_tables'] || [])
    .filter(r => r && (r.dead_tuples || 0) > 0)
    .sort((a, b) => b.dead_tuples - a.dead_tuples)
    .slice(0, 15)
  return [{
    label: 'Dead Tuples',
    data: rows.map(r => r.dead_tuples || 0),
    backgroundColor: '#8b5cf6',
    borderRadius: 4,
  }]
})

// Tamanho total por tabela em GB — top 15
const chartSizeLabels = computed(() => {
  const rows = (result.value?.phase1?.['05_tables'] || [])
    .slice(0, 15)
  return rows.map(r => r.table_name || '?')
})
const chartSizeDatasets = computed(() => {
  const rows = (result.value?.phase1?.['05_tables'] || []).slice(0, 15)
  // total_size vem como string "1.23 GB" / "456 MB" — converter para GB
  function toGb(s) {
    if (!s) return 0
    const num = parseFloat(s)
    if (isNaN(num)) return 0
    if (s.includes('TB')) return num * 1024
    if (s.includes('GB')) return num
    if (s.includes('MB')) return num / 1024
    if (s.includes('kB')) return num / 1024 / 1024
    return 0
  }
  return [
    {
      label: 'Tabela (GB)',
      data: rows.map(r => +toGb(r.table_size).toFixed(3)),
      backgroundColor: '#3b82f6',
      borderRadius: 4,
    },
    {
      label: 'Índices (GB)',
      data: rows.map(r => +toGb(r.indexes_size).toFixed(3)),
      backgroundColor: '#6366f1',
      borderRadius: 4,
    },
  ]
})

async function downloadPdf() {
  generatingPdf.value = true
  try {
    await download('pdf', `pgaudit_${auditId.slice(0, 8)}.pdf`, 'application/pdf')
  } finally {
    generatingPdf.value = false
  }
}

function printReport() {
  const prev = activeTab.value
  // Imprime sem abas — o CSS @media print já oculta o seletor de abas e mostra o conteúdo ativo
  // Forçamos 'maintenance' para garantir que os scripts apareçam
  activeTab.value = 'charts'
  setTimeout(() => {
    window.print()
    activeTab.value = prev
  }, 150)
}

async function download(ext, filename, mimeType) {
  try {
    const resp = await api.get(`/report/${auditId}/${ext}`, { responseType: 'blob' })
    const url = URL.createObjectURL(new Blob([resp.data], { type: mimeType }))
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    alert('Erro ao baixar: ' + (e.response?.data?.detail || e.message))
  }
}

async function openHtml() {
  try {
    const resp = await api.get(`/report/${auditId}/html`, { responseType: 'blob' })
    const url = URL.createObjectURL(new Blob([resp.data], { type: 'text/html' }))
    window.open(url, '_blank')
  } catch (e) {
    alert('Erro ao abrir HTML: ' + (e.response?.data?.detail || e.message))
  }
}

// ── Dados ────────────────────────────────────────────────────────────────────

onMounted(async () => {
  try {
    const { data } = await api.get(`/report/${auditId}/json`)
    report.value = data
    result.value = data  // phase1, phase2, phase3 e summary estão na raiz
  } finally {
    loading.value = false
  }
})

function formatDate(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR')
}

function fmtNum(n) {
  if (n == null) return '—'
  return Number(n).toLocaleString('pt-BR')
}

const tableColumns = [
  { key: 'schema_name', label: 'Schema' },
  { key: 'table_name', label: 'Tabela' },
  { key: 'total_size', label: 'Total' },
  { key: 'table_size', label: 'Tabela' },
  { key: 'indexes_size', label: 'Índices' },
  { key: 'live_tuples', label: 'Live' },
  { key: 'dead_tuples', label: 'Dead' },
  { key: 'dead_ratio_pct', label: 'Dead %' },
  { key: 'last_autovacuum', label: 'Autovacuum' },
]

const indexColumns = [
  { key: 'schema_name', label: 'Schema' },
  { key: 'table_name', label: 'Tabela' },
  { key: 'index_name', label: 'Índice' },
  { key: 'index_type', label: 'Tipo' },
  { key: 'index_size', label: 'Tamanho' },
  { key: 'idx_scan', label: 'Scans' },
  { key: 'is_valid', label: 'Válido' },
  { key: 'is_unique', label: 'Único' },
]

const bloatColumns = [
  { key: 'schema_name', label: 'Schema' },
  { key: 'index_name', label: 'Índice' },
  { key: 'index_size_bytes', label: 'Bytes' },
  { key: 'bloat_pct', label: 'Bloat %' },
  { key: 'avg_leaf_density', label: 'Densidade' },
  { key: 'leaf_pages', label: 'Leaf Pages' },
  { key: 'empty_pages', label: 'Empty Pages' },
]

const unusedColumns = [
  { key: 'schema_name', label: 'Schema' },
  { key: 'table_name', label: 'Tabela' },
  { key: 'index_name', label: 'Índice' },
  { key: 'index_size', label: 'Tamanho' },
  { key: 'idx_scan', label: 'Scans' },
]

const vacuumColumns = [
  { key: 'schema_name', label: 'Schema' },
  { key: 'table_name', label: 'Tabela' },
  { key: 'dead_tuples', label: 'Dead Tuples' },
  { key: 'dead_ratio_pct', label: 'Dead %' },
  { key: 'last_autovacuum', label: 'Autovacuum' },
  { key: 'vacuum_status', label: 'Status' },
]

const xidColumns = [
  { key: 'schema_name', label: 'Schema' },
  { key: 'table_name', label: 'Tabela' },
  { key: 'xid_age', label: 'XID Age' },
  { key: 'xid_status', label: 'Status' },
  { key: 'total_size', label: 'Tamanho' },
]

const dupColumns = [
  { key: 'schema_name', label: 'Schema' },
  { key: 'table_name', label: 'Tabela' },
  { key: 'total_wasted_size', label: 'Desperdício' },
  { key: 'index_def', label: 'Definição' },
]

const stmtColumns = [
  { key: 'query_snippet', label: 'Query' },
  { key: 'calls', label: 'Calls' },
  { key: 'total_exec_ms', label: 'Total ms' },
  { key: 'mean_exec_ms', label: 'Média ms' },
  { key: 'rows', label: 'Rows' },
  { key: 'cache_hit_pct', label: 'Cache Hit %' },
]
</script>
