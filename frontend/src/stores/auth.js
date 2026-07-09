import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../api.js'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('pg_token') || null)
  const username = ref(localStorage.getItem('pg_user') || null)

  const isAuthenticated = computed(() => !!token.value)

  async function login(user, password) {
    const { data } = await api.post('/auth/login', { username: user, password })
    token.value = data.access_token
    username.value = data.username
    localStorage.setItem('pg_token', data.access_token)
    localStorage.setItem('pg_user', data.username)
  }

  function logout() {
    token.value = null
    username.value = null
    localStorage.removeItem('pg_token')
    localStorage.removeItem('pg_user')
  }

  return { token, username, isAuthenticated, login, logout }
})
