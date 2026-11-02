<script setup>
// Histograms and statistics of the input and the result, side by side on one scale.
import { ref, watch } from 'vue'
import * as api from '../api.js'
import ToneHistogram from './ToneHistogram.vue'

const props = defineProps({
  disabled: Boolean,
  inputVersion: Number,
  resultVersion: Number,
})
const emit = defineEmits(['error'])

const data = ref(null)
const sides = [
  { key: 'input', title: 'Input' },
  { key: 'result', title: 'Result' },
]
const series = [
  { key: 'gray', label: 'Gray', color: '#57606a' },
  { key: 'b', label: 'Channel B', color: '#0969da' },
  { key: 'g', label: 'Channel G', color: '#1a7f37' },
  { key: 'r', label: 'Channel R', color: '#cf222e' },
]

// An answer to an older question that arrives late must not replace a newer one.
let latestRequest = 0
watch(
  [() => props.inputVersion, () => props.resultVersion, () => props.disabled],
  async () => {
    if (props.disabled) return
    const requestNumber = ++latestRequest
    try {
      const response = await api.getHistograms()
      if (requestNumber === latestRequest) data.value = response
    } catch (error) {
      if (requestNumber === latestRequest) emit('error', error)
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="histograms">
    <h2>Histograms before and after correction</h2>
    <p class="hint">
      {{ data?.bins ?? 256 }} bins, one per intensity value. All charts share one vertical scale.
      Statistics are computed on the grayscale image.
    </p>
    <table v-if="data">
      <thead>
        <tr>
          <th></th>
          <th>Mean intensity</th>
          <th>Pixels = 0</th>
          <th>Pixels = 255</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="side in sides" :key="side.key">
          <th>{{ side.title }}</th>
          <td>{{ data[side.key].stats.mean.toFixed(1) }}</td>
          <td>{{ data[side.key].stats.black_percent.toFixed(2) }} %</td>
          <td>{{ data[side.key].stats.white_percent.toFixed(2) }} %</td>
        </tr>
      </tbody>
    </table>
    <div v-if="data" class="grid">
      <div v-for="side in sides" :key="side.key">
        <h3>{{ side.title }}</h3>
        <template v-for="item in series" :key="item.key">
          <ToneHistogram
            v-if="data[side.key].histograms[item.key]"
            :values="data[side.key].histograms[item.key]"
            :y-max="data.y_max"
            :color="item.color"
            :legend="item.label"
          />
          <p v-else class="hint">{{ item.label }}: this image has one channel.</p>
        </template>
      </div>
    </div>
  </section>
</template>

<style scoped>
.histograms {
  background: white;
  border-radius: 6px;
  padding: 12px;
  margin-top: 12px;
}
h2 {
  font-size: 1.1em;
  margin: 0 0 4px;
}
h3 {
  font-size: 0.95em;
  margin: 8px 0 4px;
}
.hint {
  color: #57606a;
  font-size: 0.85em;
  margin: 0 0 8px;
}
table {
  border-collapse: collapse;
  font-size: 0.9em;
}
th,
td {
  padding: 2px 12px 2px 0;
  text-align: left;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}
</style>
