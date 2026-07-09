<template>
  <div class="p-6 max-w-3xl mx-auto">
    <h1 class="text-2xl font-bold text-white mb-2">Conexões Salvas</h1>
    <p class="text-slate-400 text-sm mb-6">
      Salve host, porta, database e usuário. <strong class="text-yellow-400">A senha nunca é armazenada</strong> — você vai informá-la cada vez que executar uma auditoria.
    </p>

    <!-- Formulário -->
    <div class="card mb-6">
      <h2 class="font-semibold text-white mb-4">Nova Conexão</h2>
      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="label">Nome</label>
          <input v-model="form.name" class="input" placeholder="producao-master" />
        </div>
        <div>
          <label class="label">Host</label>
          <input v-model="form.host" class="input" placeholder="localhost" />
        </div>
        <div>
          <label class="label">Porta</label>
          <input v-model.number="form.port" class="input" type="number" placeholder="5432" />
        </div>
        <div>
          <label class="label">Database</label>
          <input v-model="form.database" class="input" placeholder="postgres" />
        </div>
        <div class="col-span-2">
          <label class="label">Usuário</label>
          <input v-model="form.user" class="input" placeholder="postgres" />
        </div>
      </div>

      <div class="mt-3 p-3 bg-slate-900 border border-slate-700 rounded-lg text-xs text-slate-400">
        🔒 A senha do banco <strong>não é salva</strong>. Será solicitada toda vez que iniciar uma auditoria ou manutenção.
      </div>

      <div class="flex gap-2 mt-4">
        <button class="btn btn-primary" @click="save" :disabled="saving">
          {{ saving ? 'Salvando...' : 'Salvar conexão' }}
        </button>
      </div>
    </div>

    <!-- Lista -->
    <div class="grid gap-3">
      <div v-for="conn in store.connections" :key="conn.id" class="card flex items-center gap-4">
        <div class="flex-1">
          <div class="font-semibold text-white">{{ conn.name }}</div>
          <div class="text-xs text-slate-400 mt-0.5">{{ conn.user }}@{{ conn.host }}:{{ conn.port }}/{{ conn.database }}</div>
        </div>
        <button class="btn btn-danger text-xs" @click="del(conn.id)">Remover</button>
      </div>
      <div v-if="store.connections.length === 0" class="text-slate-400 text-center py-8 card">
        Nenhuma conexão salva.
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useConnectionsStore } from '../stores/connections.js'

const store = useConnectionsStore()
const form = ref({ name: '', host: 'localhost', port: 5432, database: '', user: '' })
const saving = ref(false)

onMounted(() => store.fetchConnections())

async function save() {
  if (!form.value.name || !form.value.host || !form.value.database || !form.value.user) return
  saving.value = true
  try {
    await store.createConnection(form.value)
    form.value = { name: '', host: 'localhost', port: 5432, database: '', user: '' }
  } finally {
    saving.value = false
  }
}

async function del(id) {
  if (confirm('Remover conexão?')) await store.deleteConnection(id)
}
</script>
