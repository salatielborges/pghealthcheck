<template>
  <div class="min-h-screen flex items-center justify-center bg-slate-900">
    <div class="w-full max-w-sm">

      <!-- Logo -->
      <div class="text-center mb-8">
        <div class="text-6xl mb-3">🐘</div>
        <h1 class="text-2xl font-bold text-white">PG Healthcheck</h1>
        <p class="text-slate-400 text-sm mt-1">Sistema de auditoria PostgreSQL</p>
      </div>

      <!-- Card de login -->
      <div class="card">
        <h2 class="text-lg font-semibold text-white mb-5">Entrar</h2>

        <form @submit.prevent="submit">
          <div class="mb-4">
            <label class="label">Usuário</label>
            <input
              v-model="form.username"
              class="input"
              autocomplete="username"
              placeholder="admin"
              :disabled="loading"
            />
          </div>

          <div class="mb-5">
            <label class="label">Senha</label>
            <input
              v-model="form.password"
              class="input"
              type="password"
              autocomplete="current-password"
              placeholder="••••••••"
              :disabled="loading"
            />
          </div>

          <div v-if="error" class="mb-4 p-3 bg-red-950/60 border border-red-800 rounded-lg text-red-300 text-sm">
            {{ error }}
          </div>

          <button type="submit" class="btn btn-primary w-full py-2.5" :disabled="loading">
            {{ loading ? 'Entrando...' : 'Entrar' }}
          </button>
        </form>
      </div>

      <p class="text-center text-xs text-slate-600 mt-6">
        Credenciais definidas via variável de ambiente <code class="text-slate-500">ADMIN_USER</code> / <code class="text-slate-500">ADMIN_PASSWORD</code>
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const router = useRouter()
const auth = useAuthStore()

const form = ref({ username: '', password: '' })
const loading = ref(false)
const error = ref(null)

async function submit() {
  if (!form.value.username || !form.value.password) return
  error.value = null
  loading.value = true
  try {
    await auth.login(form.value.username, form.value.password)
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || 'Erro ao autenticar'
  } finally {
    loading.value = false
  }
}
</script>
