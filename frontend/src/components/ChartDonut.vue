<template>
  <div>
    <h3 v-if="title" class="text-sm font-semibold text-slate-300 mb-3">{{ title }}</h3>
    <div v-if="!hasData" class="text-slate-500 text-sm italic text-center py-8">Sem dados suficientes</div>
    <div v-else class="flex items-center gap-6">
      <canvas ref="canvas" :height="height" style="max-width: 220px"></canvas>
      <ul class="text-xs text-slate-400 space-y-1.5">
        <li v-for="(label, i) in labels" :key="i" class="flex items-center gap-2">
          <span class="inline-block w-3 h-3 rounded-full shrink-0" :style="{ background: colors[i] }"></span>
          {{ label }}: <span class="text-slate-200 font-medium ml-1">{{ datasets[0]?.data[i] }}</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { Chart, DoughnutController, ArcElement, Tooltip, Legend } from 'chart.js'

Chart.register(DoughnutController, ArcElement, Tooltip, Legend)

const props = defineProps({
  title: String,
  labels: { type: Array, default: () => [] },
  datasets: { type: Array, default: () => [] },
  colors: { type: Array, default: () => ['#3b82f6', '#8b5cf6', '#10b981', '#f59e0b', '#ef4444'] },
  height: { type: Number, default: 200 },
})

const canvas = ref(null)
let chart = null

const hasData = computed(() => props.labels.length > 0 && props.datasets[0]?.data?.some(v => v > 0))

function buildChart() {
  if (!canvas.value || !hasData.value) return
  if (chart) chart.destroy()

  chart = new Chart(canvas.value, {
    type: 'doughnut',
    data: {
      labels: props.labels,
      datasets: props.datasets.map(ds => ({
        ...ds,
        backgroundColor: props.colors,
        borderColor: '#0f172a',
        borderWidth: 2,
      })),
    },
    options: {
      responsive: false,
      cutout: '62%',
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#1e293b',
          borderColor: '#334155',
          borderWidth: 1,
          titleColor: '#e2e8f0',
          bodyColor: '#94a3b8',
        },
      },
    },
  })
}

onMounted(buildChart)
watch(() => [props.labels, props.datasets], buildChart, { deep: true })
onBeforeUnmount(() => { if (chart) chart.destroy() })
</script>
