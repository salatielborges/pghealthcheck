<template>
  <div class="p-6 max-w-3xl mx-auto">

    <!-- Cabeçalho com banco/host -->
    <div class="mb-6">
      <div class="flex items-center gap-3">
        <span class="text-3xl">{{ statusIcon }}</span>
        <div>
          <h1 class="text-2xl font-bold text-white">
            {{ auditInfo?.connection_name || auditInfo?.database || 'Auditoria' }}
            <span class="text-slate-400 text-base font-normal">@ {{ auditInfo?.host }}</span>
          </h1>
          <p class="text-slate-400 text-xs mt-0.5">
            <span v-if="auditInfo?.connection_name" class="mr-2">{{ auditInfo.database }}</span>
            ID: {{ auditId }}
          </p>
        </div>
        <span :class="badgeClass" class="badge ml-auto text-sm px-3 py-1">{{ status?.status }}</span>
      </div>
    </div>

    <!-- Card principal -->
    <div class="card mb-4">

      <!-- Fase atual em destaque -->
      <div v-if="status?.status === 'running'" class="mb-5">
        <div class="flex items-center gap-2 mb-3">
          <span class="text-xl animate-pulse">⚙️</span>
          <span class="text-sm font-semibold text-blue-300">{{ phaseLabel }}</span>
        </div>

        <!-- Progress bar -->
        <div class="flex justify-between text-xs text-slate-400 mb-1">
          <span class="truncate max-w-xs">{{ currentScriptLabel }}</span>
          <span class="ml-2 shrink-0">{{ status.scripts_done }}/{{ status.scripts_total }}</span>
        </div>
        <div class="w-full bg-slate-700 rounded-full h-2 mb-1">
          <div
            class="bg-blue-500 h-2 rounded-full transition-all duration-500"
            :style="{ width: progressPct + '%' }"
          ></div>
        </div>
        <div class="text-right text-xs text-slate-500">{{ progressPct }}%</div>
      </div>

      <!-- Fases (stepper) -->
      <div class="grid grid-cols-4 gap-2 mb-5">
        <div
          v-for="phase in phases"
          :key="phase.key"
          :class="phaseCardClass(phase.key)"
          class="rounded-lg p-3 text-center cursor-default"
          :title="phase.description"
        >
          <div class="text-xl mb-1">{{ phaseIcon(phase.key) }}</div>
          <div class="font-semibold text-xs">{{ phase.label }}</div>
          <div class="text-xs mt-1 opacity-70 leading-tight hidden sm:block">{{ phase.subtitle }}</div>
        </div>
      </div>

      <!-- Log de scripts concluídos -->
      <div v-if="completedScripts.length > 0" class="border border-slate-700 rounded-lg overflow-hidden">
        <div class="bg-slate-900 px-3 py-2 text-xs text-slate-400 font-semibold flex justify-between">
          <span>Scripts executados</span>
          <span>{{ completedScripts.length }} concluídos</span>
        </div>
        <div class="max-h-64 overflow-y-auto">
          <div
            v-for="(s, i) in completedScripts"
            :key="i"
            class="flex items-start gap-2 px-3 py-2 border-t border-slate-800 hover:bg-slate-700/30 transition-colors"
          >
            <span class="text-emerald-400 text-xs mt-0.5 shrink-0">✓</span>
            <div class="min-w-0">
              <div class="text-xs font-medium text-slate-200 truncate">{{ s.name }}</div>
              <div class="text-xs text-slate-500 mt-0.5">{{ s.description }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Botão cancelar -->
    <div v-if="status?.status === 'running' || status?.status === 'pending'" class="mt-4 flex justify-end">
      <button @click="cancelAudit" :disabled="cancelling" class="btn btn-danger text-sm">
        {{ cancelling ? 'Cancelando...' : '⏹ Cancelar Auditoria' }}
      </button>
    </div>

    <!-- Erro -->
    <div v-if="status?.status === 'failed'" class="bg-red-950 border border-red-800 rounded-lg p-4 text-red-300 text-sm mt-4">
      <div class="font-semibold mb-1">❌ Auditoria falhou</div>
      {{ status.error }}
    </div>

    <!-- Cancelado -->
    <div v-if="status?.status === 'cancelled'" class="card text-center py-8 mt-4">
      <div class="text-3xl mb-2">⏹</div>
      <p class="text-slate-300 font-semibold mb-1">Auditoria cancelada</p>
      <p class="text-slate-500 text-sm mb-4">O processo foi interrompido após o script atual terminar.</p>
      <router-link to="/" class="btn btn-ghost text-sm">Voltar ao Dashboard</router-link>
    </div>

    <!-- Concluído -->
    <div v-if="status?.status === 'completed'" class="card text-center py-8">
      <div class="text-4xl mb-3">✅</div>
      <p class="text-emerald-400 font-semibold text-lg mb-1">Auditoria concluída!</p>
      <p class="text-slate-400 text-sm mb-5">Todos os scripts foram executados com sucesso.</p>
      <router-link :to="`/report/${auditId}`" class="btn btn-primary px-8 py-2.5">
        Ver Relatório completo →
      </router-link>
    </div>

  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAuditStore } from '../stores/audit.js'
import api from '../api.js'

const route = useRoute()
const store = useAuditStore()

const auditId = route.params.id
const status = ref(null)
const auditInfo = ref(null)
const cancelling = ref(false)
let poll = null

// Mapa completo de todos os scripts com descrição humana
const SCRIPT_META = {
  '01_inventory': { name: '01 · Inventário', description: 'Versão do PostgreSQL, uptime, conexões ativas, tamanho do banco' },
  '02_config':    { name: '02 · Configuração', description: 'Parâmetros GUC: shared_buffers, work_mem, autovacuum, WAL, checkpoint' },
  '03_extensions':{ name: '03 · Extensões', description: 'Extensões instaladas no banco (pgstattuple, pg_stat_statements, etc.)' },
  '04_database':  { name: '04 · Databases', description: 'Tamanho, conexões, cache hit ratio e deadlocks por database' },
  '05_tables':    { name: '05 · Tabelas', description: 'Top 50 tabelas por tamanho — live tuples, dead tuples, último vacuum' },
  '06_indexes':   { name: '06 · Índices', description: 'Todos os índices: tamanho, tipo, número de usos, validade' },
  '07_pgstatindex':{ name: '07 · pgstatindex', description: 'Análise interna de bloat por índice (somente índices grandes)' },
  '08_pgstattuple':{ name: '08 · pgstattuple', description: 'Análise de bloat por tabela nas top mais fragmentadas' },
  '09_bloat':     { name: '09 · Bloat estimado', description: 'Estimativa rápida de bloat via pg_catalog sem extensões' },
  '10_vacuum':    { name: '10 · Histórico Vacuum', description: 'Quando cada tabela foi varrida por último e quantas vezes' },
  '11_autovacuum':{ name: '11 · Autovacuum', description: 'Configuração do autovacuum e tabelas com atraso' },
  '12_statistics':{ name: '12 · Estatísticas', description: 'Seq scans vs index scans — tabelas com baixo uso de índice' },
  '13_pg_stat_statements': { name: '13 · Top Queries', description: 'Top 50 queries por tempo total de execução (pg_stat_statements)' },
  '14_checkpoint':{ name: '14 · Checkpoints', description: 'Checkpoints forçados vs agendados — tuning do max_wal_size' },
  '15_wal':       { name: '15 · WAL', description: 'Estatísticas de escrita WAL, posição atual, arquivo em uso' },
  '16_archive':   { name: '16 · Archive', description: 'Status do archive WAL — falhas, último arquivo arquivado' },
  '17_backup':    { name: '17 · Backup', description: 'Configuração de archive e tempo desde o último WAL arquivado' },
  '18_locks':     { name: '18 · Locks', description: 'Locks ativos, queries bloqueadas e quem está bloqueando' },
  '19_wait_events':{ name: '19 · Wait Events', description: 'Eventos de espera mais frequentes nas sessões ativas' },
  '20_replication':{ name: '20 · Replicação', description: 'Replication slots, lag, standbys conectados' },
  '21_reindex_recommendation': { name: '21 · Candidatos REINDEX', description: 'Índices inválidos, não prontos ou com alto bloat' },
  '22_analyze_recommendation': { name: '22 · Candidatos ANALYZE', description: 'Tabelas com estatísticas obsoletas que precisam de ANALYZE' },
  '23_unused_indexes': { name: '23 · Índices não usados', description: 'Índices com zero ou pouquíssimos usos — candidatos a DROP' },
  '24_duplicate_indexes': { name: '24 · Índices duplicados', description: 'Índices na mesma tabela com as mesmas colunas' },
  '25_missing_indexes': { name: '25 · Índices ausentes', description: 'Tabelas com muitos seq_scans e sem índice adequado' },
  '26_partitioning': { name: '26 · Particionamento', description: 'Tabelas particionadas, filhos e tamanhos por partição' },
  '27_toast':     { name: '27 · TOAST', description: 'Tabelas TOAST com tamanho relevante vs tabela principal' },
  '28_xid':       { name: '28 · XID Wraparound', description: 'Risco de wraparound de transaction ID por tabela' },
  '29_multixact': { name: '29 · Multixact', description: 'Risco de wraparound de multixact ID' },
  '30_report':    { name: '30 · Sumário final', description: 'Consolidação de todos os dados para o relatório' },
}

const phases = [
  {
    key: 'phase1',
    label: 'Inventário',
    subtitle: 'pg_catalog',
    icon: '📊',
    description: 'Coleta rápida via catálogo do PostgreSQL — sem impacto na performance',
  },
  {
    key: 'phase2',
    label: 'pgstatindex',
    subtitle: 'índices grandes',
    icon: '🔍',
    description: 'Analisa a estrutura interna dos índices B-tree maiores que o threshold configurado',
  },
  {
    key: 'phase3',
    label: 'pgstattuple',
    subtitle: 'top tabelas',
    icon: '🧪',
    description: 'Analisa o nível real de fragmentação (dead tuples) nas tabelas mais impactadas',
  },
  {
    key: 'generating',
    label: 'Relatório',
    subtitle: 'HTML / SQL',
    icon: '📝',
    description: 'Gera o relatório HTML offline e os scripts reindex.sql, vacuum.sql e analyze.sql',
  },
]

// Scripts que já foram concluídos (acumulados)
const completedScripts = ref([])
const seenScripts = new Set()

const statusIcon = computed(() => {
  const icons = { completed: '✅', running: '⏳', failed: '❌', pending: '🕐' }
  return icons[status.value?.status] || '❓'
})

const badgeClass = computed(() => {
  const map = { completed: 'badge-green', running: 'badge-blue', failed: 'badge-red', pending: 'badge-gray' }
  return map[status.value?.status] || 'badge-gray'
})

const phaseLabel = computed(() => {
  const labels = {
    phase1: 'Fase 1 — Coletando informações do catálogo PostgreSQL',
    phase2: 'Fase 2 — Executando pgstatindex() nos índices grandes',
    phase3: 'Fase 3 — Executando pgstattuple() nas tabelas mais fragmentadas',
    generating: 'Gerando relatório HTML, CSV e scripts de manutenção...',
  }
  return labels[status.value?.phase] || 'Iniciando...'
})

const currentScriptLabel = computed(() => {
  const raw = status.value?.current_script || ''
  const key = raw.replace('.sql', '').replace('starting pgstatindex...', '07_pgstatindex').replace('starting pgstattuple...', '08_pgstattuple').replace('generating reports...', '30_report')
  const meta = SCRIPT_META[key]
  if (meta) return meta.name + ' — ' + meta.description
  return raw
})

const progressPct = computed(() => {
  if (!status.value) return 0
  const { scripts_done, scripts_total } = status.value
  return Math.round((scripts_done / Math.max(scripts_total, 1)) * 100)
})

function phaseIcon(key) {
  const current = status.value?.phase
  const order = ['phase1', 'phase2', 'phase3', 'generating']
  const currentIdx = order.indexOf(current)
  const thisIdx = order.indexOf(key)
  if (status.value?.status === 'completed') return '✅'
  if (key === current) return '⚙️'
  if (thisIdx < currentIdx) return '✅'
  return phases.find(p => p.key === key)?.icon || '○'
}

function phaseCardClass(key) {
  const current = status.value?.phase
  const order = ['phase1', 'phase2', 'phase3', 'generating']
  const currentIdx = order.indexOf(current)
  const thisIdx = order.indexOf(key)
  if (status.value?.status === 'completed') return 'bg-emerald-900/40 border border-emerald-700'
  if (key === current) return 'bg-blue-900/60 border border-blue-600 ring-1 ring-blue-500'
  if (thisIdx < currentIdx) return 'bg-slate-700/60 border border-emerald-800/50'
  return 'bg-slate-800 border border-slate-700 opacity-40'
}

function trackCompletedScript(currentScript) {
  if (!currentScript || seenScripts.has(currentScript)) return
  seenScripts.add(currentScript)
  const key = currentScript.replace('.sql', '')
  const meta = SCRIPT_META[key]
  if (meta) {
    completedScripts.value.unshift({ name: meta.name, description: meta.description })
  }
}

async function fetchStatus() {
  try {
    const s = await store.getStatus(auditId)
    // Rastrear script anterior como concluído antes de atualizar
    if (status.value?.current_script && status.value.current_script !== s.current_script) {
      trackCompletedScript(status.value.current_script)
    }
    status.value = s
    if (s.status === 'completed' || s.status === 'failed' || s.status === 'cancelled') {
      clearInterval(poll)
    }
  } catch {}
}

async function cancelAudit() {
  if (!confirm('Cancelar a auditoria em andamento?')) return
  cancelling.value = true
  try {
    await api.post(`/audit/${auditId}/cancel`)
  } catch {
    // ignora erro — o status será atualizado pelo polling
  } finally {
    cancelling.value = false
  }
}

async function fetchAuditInfo() {
  try {
    const { data } = await api.get(`/audit/${auditId}`)
    auditInfo.value = data
  } catch {}
}

onMounted(() => {
  fetchAuditInfo()
  fetchStatus()
  poll = setInterval(fetchStatus, 2000)
})

onUnmounted(() => clearInterval(poll))
</script>
