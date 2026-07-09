<template>
  <div>
    <h3 v-if="title" class="text-sm font-semibold text-slate-300 mb-3">{{ title }}</h3>
    <div v-if="!hasData" class="text-slate-500 text-sm italic text-center py-8">Sem dados suficientes</div>
    <div v-else :style="{ height: computedHeight + 'px', position: 'relative' }">
      <canvas ref="canvas"></canvas>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { Chart, BarController, BarElement, CategoryScale, LinearScale, Tooltip, Legend } from 'chart.js'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip, Legend)

const props = defineProps({
  title: String,
  labels: { type: Array, default: () => [] },
  datasets: { type: Array, default: () => [] },
  horizontal: { type: Boolean, default: false },
})

const canvas = ref(null)
let chart = null

const hasData = computed(() => props.labels.length > 0 && props.datasets.length > 0)

// Altura dinâmica: mínimo 180px, 28px por item em gráfico horizontal, 240px fixo para vertical
const computedHeight = computed(() => {
  if (!props.horizontal) return 240
  const perItem = 28
  const min = 180
  return Math.max(min, props.labels.length * perItem + 60)
})

function buildChart() {
  if (!canvas.value || !hasData.value) return
  if (chart) chart.destroy()

  chart = new Chart(canvas.value, {
    type: 'bar',
    data: { labels: props.labels, datasets: props.datasets },
    options: {
      indexAxis: props.horizontal ? 'y' : 'x',
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          labels: { color: '#94a3b8', font: { size: 11 } },
        },
        tooltip: {
          backgroundColor: '#1e293b',
          borderColor: '#334155',
          borderWidth: 1,
          titleColor: '#e2e8f0',
          bodyColor: '#94a3b8',
        },
      },
      scales: {
        x: {
          ticks: { color: '#64748b', font: { size: 10 }, maxRotation: 35 },
          grid: { color: '#334155' },
        },
        y: {
          ticks: { color: '#64748b', font: { size: 10 } },
          grid: { color: '#334155' },
          beginAtZero: true,
        },
      },
      datasets: {
        bar: {
          maxBarThickness: 32,
        },
      },
    },
  })
}

onMounted(buildChart)
watch(() => [props.labels, props.datasets], buildChart, { deep: true })
onBeforeUnmount(() => { if (chart) chart.destroy() })
</script>
