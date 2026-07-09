<template>
  <div class="min-h-screen flex flex-col">
    <nav v-if="auth.isAuthenticated" class="bg-slate-800 border-b border-slate-700 px-6 py-3 flex items-center gap-4">
      <router-link to="/" class="flex items-center gap-2 font-bold text-lg text-white hover:text-blue-400 transition-colors">
        <span class="text-2xl">🐘</span>
        <span>PG Healthcheck</span>
        <span v-if="appVersion" class="text-xs font-normal text-slate-500 ml-1">v{{ appVersion }}</span>
      </router-link>
      <div class="ml-auto flex items-center gap-3">
        <router-link to="/connections" class="btn btn-ghost text-xs">Conexões</router-link>
        <router-link to="/new" class="btn btn-primary text-xs">+ Nova Auditoria</router-link>
        <div class="border-l border-slate-600 pl-3 flex items-center gap-2">
          <span class="text-xs text-slate-400">{{ auth.username }}</span>
          <button @click="logout" class="btn btn-ghost text-xs text-red-400 hover:text-red-300">Sair</button>
        </div>
      </div>
    </nav>
    <main class="flex-1">
      <router-view />
    </main>
    <footer v-if="auth.isAuthenticated" class="border-t border-slate-800 px-6 py-3 flex items-center justify-center gap-2 print-hide">
      <span class="text-xs text-slate-600">PG Healthcheck{{ appVersion ? ' v' + appVersion : '' }}</span>
      <span class="text-slate-700">·</span>
      <a
        href="https://github.com/salatielborges/pghealthcheck"
        target="_blank"
        rel="noopener noreferrer"
        class="text-xs text-slate-600 hover:text-blue-400 transition-colors"
      >github.com/salatielborges/pghealthcheck</a>
    </footer>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from './stores/auth.js'
import api from './api.js'

const auth = useAuthStore()
const router = useRouter()
const appVersion = ref('')

onMounted(async () => {
  try {
    const { data } = await api.get('/version')
    appVersion.value = data.version
  } catch {
    // silencia — versão não crítica
  }
})

function logout() {
  auth.logout()
  router.push('/login')
}
</script>
