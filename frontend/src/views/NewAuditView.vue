<template>
  <div class="p-6 max-w-2xl mx-auto">
    <h1 class="text-2xl font-bold text-white mb-6">Nova Auditoria</h1>

    <!-- Conexão -->
    <div class="card mb-4">
      <h2 class="font-semibold text-white mb-3">Conexão</h2>

      <div v-if="connStore.connections.length > 0" class="mb-4">
        <label class="label">Usar conexão salva</label>
        <select v-model="selectedConnId" class="input" @change="preflight = null">
          <option :value="null">— digitar manualmente —</option>
          <option v-for="c in connStore.connections" :key="c.id" :value="c.id">
            {{ c.name }} ({{ c.user }}@{{ c.database }}@{{ c.host }})
          </option>
        </select>
      </div>

      <div v-if="!selectedConnId" class="grid grid-cols-2 gap-3 mb-4">
        <div>
          <label class="label">Host</label>
          <input v-model="form.host" class="input" placeholder="localhost" @input="preflight = null" />
        </div>
        <div>
          <label class="label">Porta</label>
          <input v-model.number="form.port" class="input" type="number" @input="preflight = null" />
        </div>
        <div>
          <label class="label">Database</label>
          <input v-model="form.database" class="input" placeholder="postgres" @input="preflight = null" />
        </div>
        <div>
          <label class="label">Usuário</label>
          <input v-model="form.user" class="input" placeholder="postgres" @input="preflight = null" />
        </div>
      </div>

      <!-- Senha sempre obrigatória -->
      <div class="p-4 bg-slate-900 border border-blue-800/50 rounded-lg">
        <label class="label text-blue-300">🔑 Senha do banco PostgreSQL <span class="text-red-400">*</span></label>
        <input
          v-model="form.password"
          class="input mt-1"
          type="password"
          placeholder="Informe a senha do banco para confirmar autorização"
          autocomplete="off"
          @input="preflight = null"
        />
        <p class="text-xs text-slate-500 mt-2">A senha é usada apenas nesta sessão e nunca é armazenada.</p>
      </div>
    </div>

    <!-- Thresholds -->
    <div class="card mb-4">
      <h2 class="font-semibold text-white mb-3">Thresholds</h2>
      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="label">pgstatindex — tamanho mínimo (MB)</label>
          <input v-model.number="thresholds.pgstatindex_min_size_mb" class="input" type="number" />
          <p class="text-xs text-slate-500 mt-1">Analisa índices maiores que este tamanho</p>
        </div>
        <div>
          <label class="label">pgstattuple — top N tabelas</label>
          <input v-model.number="thresholds.pgstattuple_top_n" class="input" type="number" />
        </div>
        <div>
          <label class="label">Bloat threshold (%)</label>
          <input v-model.number="thresholds.bloat_threshold_pct" class="input" type="number" />
          <p class="text-xs text-slate-500 mt-1">Índices acima disto vão para reindex.sql</p>
        </div>
        <div>
          <label class="label">Dead tuples threshold</label>
          <input v-model.number="thresholds.dead_tuple_threshold" class="input" type="number" />
        </div>
        <div>
          <label class="label">Índice não usado — mínimo (MB)</label>
          <input v-model.number="thresholds.unused_index_min_size_mb" class="input" type="number" />
        </div>
        <div>
          <label class="label">Top N rankings</label>
          <input v-model.number="thresholds.top_n" class="input" type="number" />
        </div>
      </div>
    </div>

    <!-- Resultado do preflight -->
    <div v-if="preflight" class="card mb-4">
      <div class="flex items-center gap-2 mb-3">
        <span class="text-lg">{{ preflight.ok ? '✅' : '❌' }}</span>
        <h2 class="font-semibold text-white">
          {{ preflight.ok ? 'Verificação concluída — pronto para auditar' : 'Problemas encontrados' }}
        </h2>
      </div>
      <ul class="space-y-2">
        <li v-for="c in preflight.checks" :key="c.id" class="flex items-start gap-2 text-sm">
          <span class="shrink-0 mt-0.5">{{ c.ok ? '✓' : '✗' }}</span>
          <span :class="c.ok ? 'text-emerald-400' : 'text-red-400'">{{ c.label }}</span>
          <span v-if="c.detail && !c.ok" class="text-slate-500 text-xs ml-1">— {{ c.detail }}</span>
          <span v-else-if="c.detail" class="text-slate-500 text-xs ml-1">{{ c.detail }}</span>
        </li>
      </ul>
    </div>

    <!-- Botões -->
    <div class="flex gap-3">
      <button
        class="btn btn-ghost flex-1 py-3 text-sm"
        @click="runPreflight"
        :disabled="checking || running || !form.password"
      >
        {{ checking ? '⏳ Verificando...' : '🔍 Verificar Conexão' }}
      </button>
      <button
        class="btn btn-primary flex-1 py-3 text-base"
        @click="run"
        :disabled="running || !form.password"
      >
        {{ running ? 'Iniciando...' : '🚀 Iniciar Auditoria' }}
      </button>
    </div>

    <p v-if="!form.password" class="text-center text-xs text-slate-500 mt-2">Informe a senha do banco para continuar</p>
    <p v-if="error" class="text-red-400 text-sm mt-3 text-center">{{ error }}</p>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuditStore } from '../stores/audit.js'
import { useConnectionsStore } from '../stores/connections.js'
import api from '../api.js'

const router = useRouter()
const auditStore = useAuditStore()
const connStore = useConnectionsStore()

const selectedConnId = ref(null)
const running = ref(false)
const checking = ref(false)
const error = ref(null)
const preflight = ref(null)

const form = ref({ host: 'localhost', port: 5432, database: '', user: '', password: '' })
const thresholds = ref({
  pgstatindex_min_size_mb: 512,
  pgstattuple_top_n: 50,
  bloat_threshold_pct: 30,
  dead_tuple_threshold: 10000,
  unused_index_min_size_mb: 10,
  top_n: 50,
})

onMounted(() => connStore.fetchConnections())

function buildPayload() {
  return {
    thresholds: thresholds.value,
    password: form.value.password,
    ...(selectedConnId.value
      ? { connection_id: selectedConnId.value }
      : {
          host: form.value.host,
          port: form.value.port,
          database: form.value.database,
          user: form.value.user,
        }),
  }
}

async function runPreflight() {
  if (!form.value.password) return
  error.value = null
  checking.value = true
  preflight.value = null
  try {
    const { data } = await api.post('/audit/preflight', buildPayload())
    preflight.value = data
  } catch (e) {
    error.value = e.response?.data?.detail || e.message
  } finally {
    checking.value = false
  }
}

async function run() {
  if (!form.value.password) return
  error.value = null
  running.value = true
  try {
    const result = await auditStore.runAudit(buildPayload())
    router.push(`/audit/${result.audit_id}`)
  } catch (e) {
    error.value = e.response?.data?.detail || e.message
  } finally {
    running.value = false
  }
}
</script>
