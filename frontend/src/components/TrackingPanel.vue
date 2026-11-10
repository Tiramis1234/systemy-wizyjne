<script setup>
// Marker tracking: shows what the backend sees (grid, cell, mask), lets the user
// pick the marker color by clicking it, and starts/stops sending the position
// to the game. All detection and the game command are computed by the backend;
// this panel only edits parameters and displays the status.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import * as api from '../api.js'
import FramePreview from './FramePreview.vue'

const emit = defineEmits(['error', 'info'])

// 10 refreshes per second: enough to see the marker move; the packets to the
// game do not depend on it (the backend loop sends them on its own).
const REFRESH_FPS = 10

const params = ref(null) // MarkerParams; the backend owns the defaults
const status = ref(null)
const frame = ref(null)
const view = ref('overlay') // 'overlay' | 'mask'
const port = ref(5055) // the game's default UDP port (app/settings.py GAME_PORT)
const configPath = ref('config/marker_blue.json')
let timer = null
let active = false

// Labels and limits match HsvRange in app/core/marker.py (H is degrees / 2).
const rangeFields = [
  { key: 'h_min', label: 'H min', max: 179 },
  { key: 'h_max', label: 'H max', max: 179 },
  { key: 's_min', label: 'S min', max: 255 },
  { key: 's_max', label: 'S max', max: 255 },
  { key: 'v_min', label: 'V min', max: 255 },
  { key: 'v_max', label: 'V max', max: 255 },
]
const toleranceFields = [
  { key: 'h', label: 'H ±' },
  { key: 's', label: 'S ±' },
  { key: 'v', label: 'V ±' },
]

// Fetches the preview and the status, then schedules the next refresh.
async function refreshStep() {
  if (!active) return
  const started = performance.now()
  try {
    frame.value = await api.fetchTrackingFrame(view.value)
    status.value = await api.getTrackingStatus()
  } catch (error) {
    active = false
    emit('error', error)
    return
  }
  const elapsed = performance.now() - started
  timer = setTimeout(refreshStep, Math.max(0, 1000 / REFRESH_FPS - elapsed))
}

// Sends the edited parameters; on a rejected value the backend's ones come back.
async function sendParams() {
  try {
    params.value = await api.setTrackingParams(params.value)
  } catch (error) {
    emit('error', error)
    params.value = await api.getTrackingParams()
  }
}

async function pick(point) {
  try {
    params.value = await api.pickTrackingColor(point.x, point.y)
    emit('info', `Marker color picked at (${point.x}, ${point.y})`)
  } catch (error) {
    emit('error', error)
  }
}

async function start() {
  try {
    status.value = await api.startTracking(port.value)
    emit('info', `Sending the marker position to 127.0.0.1:${port.value}`)
  } catch (error) {
    emit('error', error)
  }
}

async function stop() {
  try {
    status.value = await api.stopTracking()
    emit('info', 'Sending stopped')
  } catch (error) {
    emit('error', error)
  }
}

async function saveConfig() {
  try {
    const saved = await api.saveTrackingConfig(configPath.value)
    emit('info', `Marker parameters saved to ${saved.path}`)
  } catch (error) {
    emit('error', error)
  }
}

async function loadConfig() {
  try {
    params.value = await api.loadTrackingConfig(configPath.value)
    emit('info', `Marker parameters loaded from ${configPath.value}`)
  } catch (error) {
    emit('error', error)
  }
}

onMounted(async () => {
  try {
    params.value = await api.getTrackingParams()
  } catch (error) {
    emit('error', error)
    return
  }
  active = true
  refreshStep()
})

// Only the refresh ends here; sending continues in the backend until Stop.
onBeforeUnmount(() => {
  active = false
  clearTimeout(timer)
})
</script>

<template>
  <div class="tracking">
    <div class="row">
      <label>
        View
        <select v-model="view">
          <option value="overlay">Frame with grid</option>
          <option value="mask">Color mask</option>
        </select>
      </label>
      <span class="hint">Click the marker on the preview to pick its color.</span>
    </div>
    <FramePreview :frame="frame" alt="Tracking preview" pickable @pick="pick" />

    <fieldset v-if="params" class="controls">
      <legend>Marker color (HSV range)</legend>
      <div class="row">
        <label v-for="field in rangeFields" :key="field.key">
          {{ field.label }}
          <input
            v-model.number="params.hsv_range[field.key]"
            type="number"
            min="0"
            :max="field.max"
            @change="sendParams"
          />
        </label>
      </div>
      <p class="hint">
        H is degrees / 2 (0–179); H min &gt; H max means a range passing through 0 (red).
      </p>
      <div class="row">
        <span>Click tolerance</span>
        <label v-for="field in toleranceFields" :key="field.key">
          {{ field.label }}
          <input
            v-model.number="params.pick_tolerance[field.key]"
            type="number"
            min="0"
            @change="sendParams"
          />
        </label>
      </div>
      <div class="row">
        <label>
          Min area [px]
          <input v-model.number="params.min_area" type="number" min="1" @change="sendParams" />
        </label>
        <label>
          <input v-model="params.mirror" type="checkbox" @change="sendParams" />
          Mirror (left ↔ right)
        </label>
        <label>
          Grid (parts per axis)
          <input
            v-model.number="params.grid_size"
            type="number"
            min="1"
            max="64"
            @change="sendParams"
          />
        </label>
      </div>
      <div class="row">
        <input v-model="configPath" class="path" aria-label="Marker configuration path" />
        <button type="button" @click="saveConfig">Save parameters</button>
        <button type="button" @click="loadConfig">Load parameters</button>
      </div>
    </fieldset>

    <fieldset class="controls">
      <legend>Game (UDP 127.0.0.1)</legend>
      <div class="row">
        <label>
          Port
          <input v-model.number="port" type="number" :disabled="status?.running" />
        </label>
        <button v-if="!status?.running" type="button" @click="start">Start sending</button>
        <button v-else type="button" @click="stop">Stop sending</button>
      </div>
      <template v-if="status">
        <p class="state" :class="{ on: status.running }">
          {{ status.running ? 'SENDING' : 'NOT SENDING' }} · packets sent:
          {{ status.packets_sent }} · game command: {{ status.command ?? 'no marker' }}
        </p>
        <p>{{ status.explanation }}</p>
        <p class="hint">{{ status.message }}</p>
      </template>
    </fieldset>
  </div>
</template>

<style scoped>
.tracking {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.controls {
  border: 1px solid #d0d7de;
  border-radius: 6px;
}
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-top: 4px;
}
input[type='number'] {
  width: 5em;
}
.path {
  flex: 1 1 240px;
  min-width: 0;
}
.state {
  font-weight: 600;
}
.state.on {
  color: #1a7f37;
}
.hint {
  color: #57606a;
  font-size: 0.85em;
  margin: 2px 0;
}
p {
  margin: 4px 0;
}
</style>
