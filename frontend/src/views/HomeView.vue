<template>
  <div class="p-6 max-w-6xl mx-auto">
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-2xl font-bold text-white">Dashboard</h1>
        <p class="text-slate-400 text-sm mt-1">Histórico de auditorias PostgreSQL</p>
      </div>
      <router-link to="/new" class="btn btn-primary">+ Nova Auditoria</router-link>
    </div>

    <div v-if="store.loading" class="text-center py-16 text-slate-400">
      Carregando...
    </div>

    <div v-else-if="store.audits.length === 0" class="card text-center py-16">
      <div class="text-5xl mb-4">🐘</div>
      <p class="text-slate-400">Nenhuma auditoria encontrada.</p>
      <router-link to="/new" class="btn btn-primary mt-4 inline-block">Iniciar primeira auditoria</router-link>
    </div>

    <div v-else class="grid gap-4">
      <div
        v-for="audit in store.audits"
        :key="audit.audit_id"
        class="card flex items-center gap-4 hover:border-slate-500 transition-colors cursor-pointer"
        @click="navigate(audit)"
      >
        <div class="text-3xl">{{ icon(audit) }}</div>
        <div class="flex-1 min-w-0">
          <div class="flex items-center gap-2 flex-wrap">
            <span class="font-semibold text-white truncate">
              {{ audit.connection_name || audit.database }}
            </span>
            <span class="text-slate-400 text-xs">{{ audit.database }} @ {{ audit.host }}</span>
            <!-- badge de saúde para auditorias completas -->
            <template v-if="audit.status === 'completed' && healthMap[audit.audit_id]">
              <span
                class="badge text-xs ml-1"
                :class="{
                  'badge-red':    healthMap[audit.audit_id].level === 'critical',
                  'badge-yellow': healthMap[audit.audit_id].level === 'warning',
                  'badge-green':  healthMap[audit.audit_id].level === 'healthy',
                }"
              >
                {{ healthLabel(healthMap[audit.audit_id]) }}
              </span>
            </template>
            <span :class="badgeClass(audit.status)" class="badge ml-auto">{{ audit.status }}</span>
          </div>
          <div class="text-xs text-slate-400 mt-1">
            {{ formatDate(audit.started_at) }}
            <span v-if="audit.finished_at"> → {{ formatDate(audit.finished_at) }}</span>
          </div>
        </div>
        <div class="text-slate-500 text-lg">›</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuditStore } from '../stores/audit.js'
import api from '../api.js'

const store = useAuditStore()
const router = useRouter()
const healthMap = ref({})

onMounted(async () => {
  await store.fetchAudits()
  // Busca health de cada auditoria concluída em paralelo
  const completed = store.audits.filter(a => a.status === 'completed')
  await Promise.all(completed.map(async (a) => {
    try {
      const { data } = await api.get(`/report/${a.audit_id}/health`)
      healthMap.value[a.audit_id] = data
    } catch {
      // silencia — sem report.json ainda
    }
  }))
})

function navigate(audit) {
  if (audit.status === 'completed') router.push(`/report/${audit.audit_id}`)
  else router.push(`/audit/${audit.audit_id}`)
}

function icon(audit) {
  if (audit.status !== 'completed') {
    const icons = { running: '⏳', failed: '❌', pending: '🕐', cancelled: '⏹' }
    return icons[audit.status] || '❓'
  }
  const h = healthMap.value[audit.audit_id]
  if (!h) return '✅'
  if (h.level === 'critical') return '🚨'
  if (h.level === 'warning') return '⚠️'
  return '✅'
}

function healthLabel(h) {
  if (h.level === 'critical') return `${h.critical} crítico${h.critical > 1 ? 's' : ''}`
  if (h.level === 'warning') return `${h.warning} aviso${h.warning > 1 ? 's' : ''}`
  return 'saudável'
}

function badgeClass(status) {
  const map = { completed: 'badge-green', running: 'badge-blue', failed: 'badge-red', pending: 'badge-gray', cancelled: 'badge-gray' }
  return map[status] || 'badge-gray'
}

function formatDate(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR')
}
</script>
