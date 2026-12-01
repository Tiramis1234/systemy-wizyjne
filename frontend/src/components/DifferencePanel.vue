<script setup>
// Reference (A) vs sample (B): two images that look the same. Four steps:
// 1. load both and show them side by side, 2. gray histograms on one scale,
// 3. gray values at the same place in both, 4. difference before / after a filter.
// All computation is done by the backend; this panel only asks and shows.
import { onMounted, ref } from 'vue'
import * as api from '../api.js'
import { previewToImage } from '../roi.js'
import ToneHistogram from './ToneHistogram.vue'

const emit = defineEmits(['error', 'info'])

const slots = [
  { slot: 'A', label: 'Reference (A)', color: '#0969da' },
  { slot: 'B', label: 'Sample (B)', color: '#bc4c00' },
]
const paths = ref({ A: '', B: '' })
const loaded = ref({ A: null, B: null }) // ImageInfo of each, null = not loaded
const version = ref(0)
const gray = ref(false) // show the grayscale versions

const histograms = ref(null)
const probeResult = ref(null)
// 2: a 5 x 5 square, enough to see whether a difference is one pixel or an area.
const PROBE_RADIUS = 2

const params = ref(null) // DifferenceParams; defaults come from the backend
const result = ref(null) // { changed_percent, marks, steps }
const maskPath = ref('output/difference_mask.png')

// Limits match DifferenceParams in app/pipeline/difference.py.
const fields = [
  { key: 'window', label: 'Window [px]', hint: 'odd, 1-101' },
  { key: 'gain', label: 'Gain', hint: '±1 → 128 ± gain, at most 127' },
  { key: 'threshold', label: 'Threshold', hint: '|filtered| above it = mark' },
  { key: 'min_area', label: 'Min area [px]', hint: 'smaller spots are dropped' },
]
const filters = [
  { value: 'median', label: 'median (removes isolated pixels)' },
  { value: 'box', label: 'box (mean)' },
  { value: 'gaussian', label: 'gaussian (weighted mean)' },
]

const bothLoaded = () => loaded.value.A && loaded.value.B

async function attempt(action) {
  try {
    await action()
  } catch (error) {
    emit('error', error)
  }
}

// After a new A or B: everything computed from the old pair is out of date.
async function onLoaded(slot, info, name) {
  loaded.value[slot] = info
  version.value += 1
  probeResult.value = null
  result.value = null
  histograms.value = null
  emit('info', `Loaded ${name} as ${slot}`)
  if (bothLoaded()) {
    histograms.value = await api.getGrayHistograms()
    await computeDifference()
  }
}

function loadPath(slot) {
  attempt(async () => onLoaded(slot, await api.loadSlot(slot, paths.value[slot]), paths.value[slot]))
}

function upload(slot, event) {
  const file = event.target.files[0]
  if (!file) return
  attempt(async () => onLoaded(slot, await api.uploadSlot(slot, file), file.name))
}

function imageUrl(slot) {
  return gray.value
    ? api.slotGrayUrl(slot, version.value)
    : api.comparisonImageUrl(slot, version.value)
}

// A click on either image probes the same place in both.
function probeAt(event) {
  if (!bothLoaded()) return
  const img = event.currentTarget
  const natural = { width: img.naturalWidth, height: img.naturalHeight }
  const point = previewToImage(event.clientX, event.clientY, img.getBoundingClientRect(), natural)
  // previewToImage allows x = width (end of a ROI drag); a pixel index ends at width - 1.
  const x = Math.min(point.x, natural.width - 1)
  const y = Math.min(point.y, natural.height - 1)
  attempt(async () => {
    probeResult.value = await api.probePoint(x, y, PROBE_RADIUS)
  })
}

async function computeDifference() {
  try {
    result.value = await api.computeDifference(params.value)
    version.value += 1
  } catch (error) {
    result.value = null
    emit('error', error)
  }
}

function saveMask() {
  attempt(async () => {
    const saved = await api.saveDifferenceMask(maskPath.value)
    emit('info', `Difference mask saved to ${saved.path}`)
  })
}

const sign = (value) => (value > 0 ? `+${value}` : `${value}`)

onMounted(() =>
  attempt(async () => {
    params.value = await api.getDifferenceDefaults()
  }),
)
</script>

<template>
  <section class="evidence">
    <h2>Reference vs sample (two images that look the same)</h2>

    <h3>1. Images side by side</h3>
    <div class="columns">
      <div v-for="item in slots" :key="item.slot" class="column">
        <strong>{{ item.label }}</strong>
        <div class="row">
          <input v-model="paths[item.slot]" class="path" :aria-label="`${item.label} path`" />
          <button type="button" @click="loadPath(item.slot)">Load</button>
          <input type="file" accept=".png,.jpg,.jpeg" @change="upload(item.slot, $event)" />
        </div>
        <img
          v-if="loaded[item.slot]"
          :src="imageUrl(item.slot)"
          :alt="item.label"
          class="probe-target"
          @click="probeAt"
        />
        <span v-else class="hint">Not loaded</span>
        <span v-if="loaded[item.slot]" class="hint">
          {{ loaded[item.slot].width }} × {{ loaded[item.slot].height }} px,
          {{ loaded[item.slot].channels }} channels
        </span>
      </div>
    </div>
    <label><input v-model="gray" type="checkbox" /> Grayscale (Y = 0.299 R + 0.587 G + 0.114 B)</label>

    <template v-if="histograms">
      <h3>2. Gray histograms (one vertical scale)</h3>
      <div class="columns">
        <div v-for="item in slots" :key="item.slot" class="column">
          <ToneHistogram
            :values="histograms[item.slot]"
            :y-max="histograms.y_max"
            :color="item.color"
            :legend="item.label"
          />
          <span class="hint">
            mean {{ histograms[`stats_${item.slot}`].mean.toFixed(3) }}, std
            {{ histograms[`stats_${item.slot}`].std.toFixed(3) }}
          </span>
        </div>
      </div>
      <p :class="histograms.difference.identical ? 'same' : 'differs'">
        {{
          histograms.difference.identical
            ? 'The histograms are identical.'
            : `The histograms are NOT identical: ${histograms.difference.bins_different} of 256 gray levels have a different count.`
        }}
      </p>
      <p v-if="!histograms.difference.identical" class="hint">
        Largest difference: {{ histograms.difference.largest_bin_difference.toFixed(4) }} % of pixels
        at gray level {{ histograms.difference.largest_at }}; pixels that changed level:
        {{ histograms.difference.moved_percent.toFixed(3) }} %. Too small to see on the charts,
        so the change is tiny but present. Equal histograms would not prove equal images (pixels
        can swap places); different ones prove the images differ.
      </p>
    </template>

    <template v-if="bothLoaded()">
      <h3>3. Gray values at the same place</h3>
      <p class="hint">
        Click a point on either image. Shown: a {{ 2 * PROBE_RADIUS + 1 }} ×
        {{ 2 * PROBE_RADIUS + 1 }} square of gray values in A, in B and B − A.
      </p>
      <div v-if="probeResult" class="probe">
        <div v-for="table in ['a', 'b', 'difference']" :key="table">
          <strong>{{ { a: 'A', b: 'B', difference: 'B − A' }[table] }}</strong>
          <table>
            <tr v-for="(row, r) in probeResult[table]" :key="r">
              <td
                v-for="(value, c) in row"
                :key="c"
                :class="table === 'difference' && value !== 0 ? (value > 0 ? 'up' : 'down') : ''"
              >
                {{ table === 'difference' ? sign(value) : value }}
              </td>
            </tr>
          </table>
        </div>
        <span class="hint">top-left corner: x = {{ probeResult.x }}, y = {{ probeResult.y }}</span>
      </div>
    </template>

    <template v-if="bothLoaded() && params">
      <h3>4. Difference before and after a filter</h3>
      <div class="row">
        <label>
          Filter
          <select v-model="params.filter">
            <option v-for="option in filters" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </label>
        <label v-for="field in fields" :key="field.key" :title="field.hint">
          {{ field.label }}
          <input v-model.number="params[field.key]" type="number" class="number" />
        </label>
        <button type="button" @click="computeDifference">Compute</button>
      </div>
      <template v-if="result">
        <div class="columns">
          <div class="column">
            <strong>Before the filter (B − A amplified, gray = no change)</strong>
            <img :src="api.differenceImageUrl('raw', version)" alt="Difference before filter" />
          </div>
          <div class="column">
            <strong>After the {{ params.filter }} filter</strong>
            <img :src="api.differenceImageUrl('filtered', version)" alt="Difference after filter" />
          </div>
        </div>
        <ol class="steps">
          <li v-for="(step, index) in result.steps" :key="index">{{ step }}</li>
        </ol>
        <strong>Marks on B (green = brighter, red = darker)</strong>
        <img :src="api.differenceImageUrl('overlay', version)" alt="Marks on the sample" />
        <table v-if="result.marks.length" class="marks">
          <tr>
            <th>#</th>
            <th>x</th>
            <th>y</th>
            <th>Area [px]</th>
            <th>B vs A</th>
          </tr>
          <tr v-for="(mark, index) in result.marks" :key="index">
            <td>{{ index + 1 }}</td>
            <td>{{ mark.x.toFixed(0) }}</td>
            <td>{{ mark.y.toFixed(0) }}</td>
            <td>{{ mark.area }}</td>
            <td :class="mark.sign > 0 ? 'up' : 'down'">
              {{ mark.sign > 0 ? '+1 brighter' : '−1 darker' }}
            </td>
          </tr>
        </table>
        <div class="row">
          <input v-model="maskPath" class="path" aria-label="Difference mask path" />
          <button type="button" @click="saveMask">Save mask (PNG)</button>
        </div>
      </template>
    </template>
  </section>
</template>

<style scoped>
.evidence {
  background: white;
  border-radius: 6px;
  padding: 12px;
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
h2 {
  font-size: 1.1em;
  margin: 0;
}
h3 {
  font-size: 1em;
  margin: 8px 0 0;
}
.columns {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}
.column {
  flex: 1 1 320px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.path {
  flex: 1 1 200px;
  min-width: 0;
}
.number {
  width: 5em;
}
img {
  max-width: 100%;
  border-radius: 4px;
}
.probe-target {
  cursor: crosshair;
}
.probe {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: flex-end;
}
table {
  border-collapse: collapse;
  font-family: ui-monospace, monospace;
  font-size: 0.9em;
}
td,
th {
  border: 1px solid #d0d7de;
  padding: 2px 6px;
  text-align: right;
}
.up {
  color: #1a7f37;
  font-weight: 600;
}
.down {
  color: #cf222e;
  font-weight: 600;
}
.same {
  color: #1a7f37;
}
.differs {
  color: #cf222e;
  font-weight: 600;
}
.steps {
  margin: 0;
  padding-left: 1.4em;
}
.hint {
  color: #57606a;
  font-size: 0.85em;
  margin: 0;
}
</style>
