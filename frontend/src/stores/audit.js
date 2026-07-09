import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api.js'

export const useAuditStore = defineStore('audit', () => {
  const audits = ref([])
  const loading = ref(false)

  async function fetchAudits() {
    loading.value = true
    try {
      const { data } = await api.get('/audit')
      audits.value = data
    } finally {
      loading.value = false
    }
  }

  async function runAudit(payload) {
    const { data } = await api.post('/audit/run', payload)
    return data
  }

  async function getStatus(auditId) {
    const { data } = await api.get(`/audit/${auditId}/status`)
    return data
  }

  async function getReport(auditId) {
    const { data } = await api.get(`/audit/${auditId}`)
    return data
  }

  return { audits, loading, fetchAudits, runAudit, getStatus, getReport }
})
