import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api.js'

export const useConnectionsStore = defineStore('connections', () => {
  const connections = ref([])
  const loading = ref(false)

  async function fetchConnections() {
    loading.value = true
    try {
      const { data } = await api.get('/connections')
      connections.value = data
    } finally {
      loading.value = false
    }
  }

  async function createConnection(payload) {
    // Nunca envia senha — removida do payload por segurança
    const { name, host, port, database, user } = payload
    const { data } = await api.post('/connections', { name, host, port, database, user })
    await fetchConnections()
    return data
  }

  async function deleteConnection(id) {
    await api.delete(`/connections/${id}`)
    connections.value = connections.value.filter(c => c.id !== id)
  }

  return { connections, loading, fetchConnections, createConnection, deleteConnection }
})
