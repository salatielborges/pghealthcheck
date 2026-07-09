<template>
  <div>
    <div class="flex items-center justify-between mb-3">
      <h2 class="font-semibold text-white">{{ title }}</h2>
      <span class="text-xs text-slate-400">{{ rows.length }} registros</span>
    </div>

    <div v-if="!rows.length" class="text-slate-400 text-sm py-8 text-center">Sem dados</div>

    <div v-else class="overflow-x-auto rounded-lg border border-slate-700">
      <table class="w-full text-sm">
        <thead>
          <tr class="bg-slate-900">
            <th
              v-for="col in columns"
              :key="col.key"
              class="px-3 py-2 text-left text-xs text-slate-400 font-semibold uppercase tracking-wider whitespace-nowrap cursor-pointer hover:text-white"
              @click="sort(col.key)"
            >
              {{ col.label }}
              <span v-if="sortKey === col.key">{{ sortDir === 'asc' ? ' ↑' : ' ↓' }}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(row, i) in sorted"
            :key="i"
            class="border-t border-slate-800 hover:bg-slate-700/50 transition-colors"
          >
            <td
              v-for="col in columns"
              :key="col.key"
              class="px-3 py-2 whitespace-nowrap max-w-xs truncate"
              :title="String(row[col.key] ?? '')"
            >
              <span v-if="row[col.key] === true" class="badge badge-green">sim</span>
              <span v-else-if="row[col.key] === false" class="badge badge-gray">não</span>
              <span v-else-if="isStatusField(col.key, row[col.key])" :class="statusClass(row[col.key])" class="badge">
                {{ row[col.key] }}
              </span>
              <span v-else>{{ fmt(row[col.key]) }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  title: String,
  rows: { type: Array, default: () => [] },
  columns: { type: Array, default: () => [] },
})

const sortKey = ref(null)
const sortDir = ref('desc')

function sort(key) {
  if (sortKey.value === key) sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
  else { sortKey.value = key; sortDir.value = 'desc' }
}

const sorted = computed(() => {
  if (!sortKey.value) return props.rows
  return [...props.rows].sort((a, b) => {
    const va = a[sortKey.value] ?? ''
    const vb = b[sortKey.value] ?? ''
    const cmp = typeof va === 'number' ? va - vb : String(va).localeCompare(String(vb))
    return sortDir.value === 'asc' ? cmp : -cmp
  })
})

function fmt(val) {
  if (val == null) return '—'
  if (typeof val === 'number') return val.toLocaleString('pt-BR')
  return val
}

function isStatusField(key, val) {
  if (!val || typeof val !== 'string') return false
  const statusFields = ['vacuum_status', 'xid_status', 'mxid_status', 'archive_status', 'backup_status', 'analyze_status']
  return statusFields.includes(key)
}

function statusClass(val) {
  if (!val) return 'badge-gray'
  const v = val.toUpperCase()
  if (v.includes('CRITICAL') || v.includes('INVALID') || v.includes('NEVER')) return 'badge-red'
  if (v.includes('WARNING') || v.includes('OVERDUE') || v.includes('ATTENTION')) return 'badge-yellow'
  if (v === 'OK') return 'badge-green'
  return 'badge-gray'
}
</script>
