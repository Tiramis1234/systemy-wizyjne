<script setup>
// Difference B − A of the inputs stored in the lighting comparison (A = reference).
// Shows changes too small to see (±1 level): amplified, as a mask and as colored
// marks on B. All computation is done by the backend.
import { onMounted, ref } from 'vue'
import * as api from '../api.js'

defineProps({ disabled: Boolean })
const emit = defineEmits(['error', 'info'])

const params = ref(null) // DifferenceParams; defaults come from the backend
const result = ref(null) // { changed_percent, marks, steps }
const version = ref(0)
const view = ref('overlay')
const maskPath = ref('output/difference_mask.png')

// Limits match DifferenceParams in app/pipeline/difference.py.
const fields = [
  { key: 'gain', label: 'Gain', hint: '(0; 127], ±1 → 128 ± gain' },
  { key: 'window', label: 'Window [px]', hint: '[1; 101], mean that cancels noise' },
  { key: 'threshold', label: 'Threshold', hint: '> 0, |mean| above it = mark' },
  { key: 'min_area', label: 'Min area [px]', hint: '≥ 1, smaller spots are dropped' },
]
const views = [
  { value: 'overlay', label: 'Marks on B (green = brighter, red = darker)' },
  { value: 'amplified', label: 'Amplified difference (gray = no change)' },
  { value: 'mask', label: 'Mask of the marks' },
]

async function compute() {
  try {
    result.value = await api.computeDifference(params.value)
    version.value += 1
  } catch (error) {
    result.value = null
    emit('error', error)
  }
}

async function saveMask() {
  try {
    const saved = await api.saveDifferenceMask(maskPath.value)
    emit('info', `Difference mask saved to ${saved.path}`)
  } catch (error) {
    emit('error', error)
  }
}

onMounted(async () => {
  try {
    params.value = await api.getDifferenceDefaults()
  } catch (error) {
    emit('error', error)
  }
})
</script>

<template>
  <section class="difference">
    <h2>Difference B − A (hidden marks)</h2>
    <p class="hint">
      Store the reference as A and the checked image as B above, then compute. Random ±1 noise
      cancels out in the window mean; areas changed in one direction remain.
    </p>
    <div v-if="params" class="row">
      <label v-for="field in fields" :key="field.key" :title="field.hint">
        {{ field.label }}
        <input v-model.number="params[field.key]" type="number" class="number" />
      </label>
      <button type="button" :disabled="disabled" @click="compute">Compute difference</button>
    </div>

    <template v-if="result">
      <label>
        View
        <select v-model="view">
          <option v-for="option in views" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </label>
      <img :src="api.differenceImageUrl(view, version)" alt="Difference B − A" />

      <ol class="steps">
        <li v-for="(step, index) in result.steps" :key="index">{{ step }}</li>
      </ol>
      <table v-if="result.marks.length">
        <thead>
          <tr>
            <th>#</th>
            <th>x</th>
            <th>y</th>
            <th>Area [px]</th>
            <th>B vs A</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(mark, index) in result.marks" :key="index">
            <td>{{ index + 1 }}</td>
            <td>{{ mark.x.toFixed(0) }}</td>
            <td>{{ mark.y.toFixed(0) }}</td>
            <td>{{ mark.area }}</td>
            <td :class="mark.sign > 0 ? 'up' : 'down'">
              {{ mark.sign > 0 ? '+1 brighter' : '−1 darker' }}
            </td>
          </tr>
        </tbody>
      </table>
      <div class="row">
        <input v-model="maskPath" class="path" aria-label="Difference mask path" />
        <button type="button" @click="saveMask">Save mask (PNG)</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.difference {
  background: white;
  border-radius: 6px;
  padding: 12px;
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
h2 {
  font-size: 1em;
  margin: 0;
}
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.number {
  width: 5em;
}
.path {
  flex: 1 1 240px;
  min-width: 0;
}
img {
  max-width: 100%;
  border-radius: 4px;
}
.steps {
  margin: 0;
  padding-left: 1.4em;
}
table {
  border-collapse: collapse;
  font-size: 0.9em;
}
th,
td {
  border: 1px solid #d0d7de;
  padding: 2px 8px;
  text-align: right;
}
.up {
  color: #1a7f37;
}
.down {
  color: #cf222e;
}
.hint {
  color: #57606a;
  font-size: 0.85em;
  margin: 0;
}
</style>
