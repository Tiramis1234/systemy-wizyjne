<script setup>
// Segmentation of the current result: one or two masks, AND / OR, NOT, ROI.
// Only edits the parameters and shows what the backend computed: the mask, the
// result with the mask applied and every step with its share of object pixels.
import { onMounted, ref, watch } from 'vue'
import * as api from '../api.js'
import { createLatestRunner } from '../latestRunner.js'
import ImageViewer from './ImageViewer.vue'
import MaskControls from './MaskControls.vue'

const props = defineProps({
  disabled: Boolean, // no input image yet
  resultVersion: Number, // bumped by App.vue whenever the pipeline result changes
})
const emit = defineEmits(['error', 'info'])

// Same delay as App.vue: one request after the user stops dragging a slider.
const RECOMPUTE_DELAY_MS = 250

const params = ref(null) // SegmentationParams; the backend owns the defaults
const response = ref(null) // last answer: size, steps, white %, Otsu thresholds
const version = ref(0) // forces the mask previews to reload
const maskPath = ref('output/mask.png') // output/ is created by the backend at startup
const configPath = ref('config/segment_otsu.json')

const runner = createLatestRunner(api.applySegmentation, {
  onResult(answer) {
    response.value = answer
    version.value += 1
  },
  onError(error) {
    response.value = null
    emit('error', error)
  },
})

let timer = null
function recompute() {
  if (props.disabled || !params.value) return
  clearTimeout(timer)
  timer = setTimeout(() => runner.request(params.value), RECOMPUTE_DELAY_MS)
}

watch(params, recompute, { deep: true })
// A new result means the backend dropped the old mask, so it is computed again.
watch(() => props.resultVersion, recompute)

// The second mask starts as a copy of the first one, switched to HSV: a typical
// pair is "brightness threshold" + "color range". No defaults are copied here.
function toggleSecond(event) {
  if (event.target.checked) {
    params.value.second = { ...structuredClone(params.value.first), method: 'hsv', invert: false }
  } else {
    params.value.second = null
  }
}

// The ROI starts as the whole image; the user narrows it by dragging on the mask.
function toggleRoi(event) {
  if (event.target.checked && response.value) {
    params.value.roi = { x: 0, y: 0, width: response.value.width, height: response.value.height }
  } else {
    params.value.roi = null
  }
}

function maskInfo() {
  const answer = response.value
  return answer ? { width: answer.width, height: answer.height, channels: 1, dtype: 'uint8' } : null
}

async function saveMask() {
  try {
    const saved = await api.saveMask(maskPath.value)
    emit('info', `Mask saved to ${saved.path}`)
  } catch (error) {
    emit('error', error)
  }
}

async function saveConfig() {
  try {
    const saved = await api.saveSegmentationConfig(configPath.value)
    emit('info', `Segmentation parameters saved to ${saved.path}`)
  } catch (error) {
    emit('error', error)
  }
}

// The loaded parameters replace the form; the watcher then recomputes the mask.
async function loadConfig() {
  try {
    params.value = await api.loadSegmentationConfig(configPath.value)
    emit('info', `Segmentation parameters loaded from ${configPath.value}`)
  } catch (error) {
    emit('error', error)
  }
}

onMounted(async () => {
  try {
    params.value = await api.getSegmentationParams()
  } catch (error) {
    emit('error', error)
  }
})
</script>

<template>
  <section class="segmentation">
    <h2>Segmentation (mask of the result)</h2>
    <p class="hint">
      Works on the result above, so geometry, tone correction and equalization can prepare the
      image first. Order: first mask → second mask (AND / OR) → NOT → ROI.
    </p>

    <fieldset v-if="params" :disabled="disabled" class="plain">
      <MaskControls
        v-model="params.first"
        legend="First mask"
        :otsu-threshold="response?.otsu_thresholds['first mask']"
      />

      <div class="row">
        <label>
          <input type="checkbox" :checked="!!params.second" @change="toggleSecond" />
          Second mask
        </label>
        <label v-if="params.second">
          Join with
          <select v-model="params.operation">
            <option value="or">OR (either mask)</option>
            <option value="and">AND (both masks)</option>
          </select>
        </label>
      </div>
      <MaskControls
        v-if="params.second"
        v-model="params.second"
        legend="Second mask"
        :otsu-threshold="response?.otsu_thresholds['second mask']"
      />

      <div class="row">
        <label>
          <input v-model="params.invert" type="checkbox" />
          NOT (invert the final mask)
        </label>
        <label>
          <input type="checkbox" :checked="!!params.roi" @change="toggleRoi" />
          Restrict to ROI
        </label>
        <template v-if="params.roi">
          <label v-for="key in ['x', 'y', 'width', 'height']" :key="key">
            {{ key }}
            <input v-model.number="params.roi[key]" type="number" class="number" />
          </label>
          <span class="hint">or drag a rectangle on the mask</span>
        </template>
      </div>
    </fieldset>

    <div class="viewers">
      <ImageViewer
        title="Mask (white = object)"
        :src="response ? api.segmentationImageUrl('mask', version) : null"
        :info="maskInfo()"
        :selectable="!!params?.roi"
        :roi="params?.roi"
        @select-roi="(roi) => (params.roi = roi)"
      />
      <ImageViewer
        title="Result with the mask applied"
        :src="response ? api.segmentationImageUrl('masked', version) : null"
      />
    </div>

    <template v-if="response">
      <h3>Why this mask</h3>
      <ol class="steps">
        <li v-for="(step, index) in response.steps" :key="index">
          {{ step.name }} → <strong>{{ step.white_percent.toFixed(2) }} %</strong> object pixels
        </li>
      </ol>
    </template>

    <fieldset class="plain" :disabled="disabled || !response">
      <div class="row">
        <input v-model="maskPath" class="path" aria-label="Mask path" />
        <button type="button" @click="saveMask">Save mask (PNG)</button>
        <a v-if="response" :href="api.maskDownloadUrl()" download="mask.png">Download mask</a>
      </div>
    </fieldset>
    <div class="row">
      <input v-model="configPath" class="path" aria-label="Segmentation configuration path" />
      <button type="button" :disabled="disabled || !response" @click="saveConfig">
        Save parameters
      </button>
      <button type="button" @click="loadConfig">Load parameters</button>
    </div>
  </section>
</template>

<style scoped>
.segmentation {
  background: white;
  border-radius: 6px;
  padding: 12px;
  margin-top: 12px;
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
  margin: 4px 0 0;
}
.plain {
  border: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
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
.viewers {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}
.steps {
  margin: 0;
  padding-left: 1.4em;
}
.hint {
  color: #57606a;
  font-size: 0.85em;
  margin: 2px 0;
}
</style>
