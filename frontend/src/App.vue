<script setup>
import { onMounted, ref, watch } from 'vue'
import * as api from './api.js'
import { createLatestRunner } from './latestRunner.js'
import CameraControls from './components/CameraControls.vue'
import ChannelPanel from './components/ChannelPanel.vue'
import ComparePanel from './components/ComparePanel.vue'
import ConfigControls from './components/ConfigControls.vue'
import DifferencePanel from './components/DifferencePanel.vue'
import EqualizationControls from './components/EqualizationControls.vue'
import GeometryControls from './components/GeometryControls.vue'
import HistogramPanel from './components/HistogramPanel.vue'
import ImageSourceControls from './components/ImageSourceControls.vue'
import ImageViewer from './components/ImageViewer.vue'
import InterpolationPanel from './components/InterpolationPanel.vue'
import MessageBar from './components/MessageBar.vue'
import PipelineSteps from './components/PipelineSteps.vue'
import ResultControls from './components/ResultControls.vue'
import SegmentationPanel from './components/SegmentationPanel.vue'
import ToneControls from './components/ToneControls.vue'
import VideoControls from './components/VideoControls.vue'

const samples = ref([])
const sourceTab = ref('image') // 'image' | 'video' | 'camera'
const sourceTabs = [
  { value: 'image', label: 'Image file' },
  { value: 'video', label: 'Video file' },
  { value: 'camera', label: 'Camera' },
]
const message = ref(null)

const inputInfo = ref(null)
const inputVersion = ref(0) // bumped after every change, forces the <img> to reload
const resultInfo = ref(null)
const resultVersion = ref(0)

// Pipeline parameters; the backend owns the defaults, so they are fetched, not copied here.
const params = ref(null)
const steps = ref([])

// Wait this long after the last change before recomputing, so dragging a value
// or typing a number sends one request instead of one per keystroke.
const RECOMPUTE_DELAY_MS = 250

function showError(error) {
  message.value = { kind: 'error', text: error.message }
}

function showInfo(text) {
  message.value = { kind: 'info', text }
}

// Runs an API call; errors become a message instead of breaking the interface.
async function run(action) {
  try {
    await action()
  } catch (error) {
    showError(error)
  }
}

function onResultChanged(info) {
  resultInfo.value = info
  resultVersion.value += 1
}

// Replaces the form contents with the backend's parameters (after load or reset).
// Marked as "synced", so the watcher below does not send them straight back.
let syncingParams = false
async function syncParams() {
  syncingParams = true
  params.value = await api.getPipelineParams()
  steps.value = []
}

// Only one pipeline request runs at a time, and the preview shows the newest parameters.
const pipelineRunner = createLatestRunner(api.applyPipeline, {
  onResult(response) {
    onResultChanged(response.result)
    steps.value = response.steps
    message.value = null
  },
  onError: showError,
})

let recomputeTimer = null
watch(
  params,
  () => {
    if (syncingParams) {
      syncingParams = false
      return
    }
    if (!inputInfo.value) return
    clearTimeout(recomputeTimer)
    recomputeTimer = setTimeout(() => pipelineRunner.request(params.value), RECOMPUTE_DELAY_MS)
  },
  { deep: true },
)

// Stops planned and running recomputations, so they cannot overwrite what comes next.
async function stopRecomputing() {
  clearTimeout(recomputeTimer)
  await pipelineRunner.cancel()
}

// A new input resets the result and the parameters (see Workspace.set_input).
async function onInputLoaded(info, sourceName) {
  await stopRecomputing()
  inputInfo.value = info
  inputVersion.value += 1
  onResultChanged(info)
  showInfo(`Loaded ${sourceName}`)
  await run(syncParams)
}

function loadPath(path) {
  run(async () => {
    await stopRecomputing()
    await onInputLoaded(await api.loadImageFromPath(path), path)
  })
}

function upload(file) {
  run(async () => {
    await stopRecomputing()
    await onInputLoaded(await api.uploadImage(file), file.name)
  })
}

function resetResult() {
  run(async () => {
    await stopRecomputing()
    onResultChanged(await api.resetResult())
    await syncParams()
    showInfo('Reset: base image, default parameters, no ROI')
  })
}

function saveResult(path) {
  run(async () => {
    const saved = await api.saveResult(path)
    showInfo(`Saved result to ${saved.path}`)
  })
}

function saveConfig(path) {
  run(async () => {
    const saved = await api.saveConfig(path)
    showInfo(`Saved parameters to ${saved.path}`)
  })
}

// The loaded parameters replace the form; the watcher then recomputes the result.
function loadConfig(path) {
  run(async () => {
    params.value = await api.loadConfig(path)
    showInfo(`Loaded parameters from ${path}`)
  })
}

onMounted(() =>
  run(async () => {
    samples.value = await api.listSamples()
    await syncParams()
  }),
)
</script>

<template>
  <main>
    <h1>Machine Vision Systems</h1>
    <MessageBar :message="message" @dismiss="message = null" />

    <section class="panel">
      <nav class="tabs">
        <button
          v-for="tab in sourceTabs"
          :key="tab.value"
          type="button"
          :class="{ active: sourceTab === tab.value }"
          @click="sourceTab = tab.value"
        >
          {{ tab.label }}
        </button>
      </nav>
      <ImageSourceControls
        v-show="sourceTab === 'image'"
        :samples="samples"
        @load-path="loadPath"
        @upload="upload"
      />
      <VideoControls
        v-show="sourceTab === 'video'"
        :samples="samples"
        @error="showError"
        @info="showInfo"
        @captured="onInputLoaded"
      />
      <CameraControls
        v-show="sourceTab === 'camera'"
        @error="showError"
        @info="showInfo"
        @captured="onInputLoaded"
      />
    </section>

    <section class="panel">
      <GeometryControls
        v-if="params"
        v-model="params"
        :disabled="!inputInfo"
        :input="inputInfo"
      />
      <ToneControls v-if="params" v-model="params.tone" :disabled="!inputInfo" />
      <EqualizationControls v-if="params" v-model="params.equalization" :disabled="!inputInfo" />
      <ConfigControls :disabled="!inputInfo" @save="saveConfig" @load="loadConfig" />
      <ResultControls :disabled="!inputInfo" @reset="resetResult" @save="saveResult" />
    </section>

    <div class="viewers">
      <ImageViewer
        title="Input (drag to select ROI)"
        :src="inputInfo ? api.inputImageUrl(inputVersion) : null"
        :info="inputInfo"
        :selectable="!!params"
        :roi="params?.roi"
        @select-roi="(roi) => (params.roi = roi)"
      />
      <ImageViewer
        title="Result"
        :src="resultInfo ? api.resultImageUrl(resultVersion) : null"
        :info="resultInfo"
      />
    </div>
    <PipelineSteps :input="inputInfo" :steps="steps" />

    <SegmentationPanel
      :disabled="!inputInfo"
      :result-version="resultVersion"
      @error="showError"
      @info="showInfo"
    />

    <ChannelPanel
      :disabled="!inputInfo"
      :input-version="inputVersion"
      :result-version="resultVersion"
      @error="showError"
    />

    <HistogramPanel
      :disabled="!inputInfo"
      :input-version="inputVersion"
      :result-version="resultVersion"
      @error="showError"
    />

    <InterpolationPanel
      :disabled="!inputInfo"
      :input="inputInfo"
      @error="showError"
      @info="showInfo"
    />

    <ComparePanel :disabled="!inputInfo" @error="showError" @info="showInfo" />
    <DifferencePanel :disabled="!inputInfo" @error="showError" @info="showInfo" />
  </main>
</template>

<style scoped>
h1 {
  font-size: 1.4em;
  margin: 0 0 12px;
}
.panel {
  background: white;
  border-radius: 6px;
  padding: 12px;
  margin-bottom: 12px;
}
.panel > * + * {
  margin-top: 10px;
}
.tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 10px;
}
.tabs button {
  border: 1px solid #8c959f;
  background: white;
  padding: 4px 12px;
  border-radius: 4px;
  cursor: pointer;
}
.tabs button.active {
  background: #1f2328;
  color: white;
}
.viewers {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}
</style>
