<template>
  <div :class="cardClass" class="rounded-xl border p-4 text-center">
    <div class="text-xs uppercase tracking-wider mb-1" :class="labelClass">{{ label }}</div>
    <div class="text-xl font-bold" :class="valueClass">{{ value ?? '—' }}</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  label: String,
  value: [String, Number],
  danger: Boolean,
  warn: Boolean,
  ok: Boolean,
})

const cardClass = computed(() => {
  if (props.danger) return 'bg-red-950/40 border-red-800'
  if (props.warn) return 'bg-yellow-950/40 border-yellow-800'
  if (props.ok) return 'bg-emerald-950/40 border-emerald-800'
  return 'bg-slate-800 border-slate-700'
})

const labelClass = computed(() => {
  if (props.danger) return 'text-red-400'
  if (props.warn) return 'text-yellow-400'
  if (props.ok) return 'text-emerald-400'
  return 'text-slate-400'
})

const valueClass = computed(() => {
  if (props.danger) return 'text-red-300'
  if (props.warn) return 'text-yellow-300'
  if (props.ok) return 'text-emerald-300'
  return 'text-white'
})
</script>
