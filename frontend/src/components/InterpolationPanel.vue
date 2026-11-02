<script setup>
// Compares NEAREST, LINEAR and AREA on the same base image and the same target
// size. A zoom with "pixelated" rendering shows the real pixels, so the effect
// on thin lines is visible instead of being smoothed again by the browser.
import { onBeforeUnmount, ref } from 'vue'
import { fetchInterpolation } from '../api.js'

const props = defineProps({
  disabled: Boolean,
  input: Object, // ImageInfo of the base image
})
const emit = defineEmits(['error', 'info'])

const methods = [
  { value: 'nearest', label: 'INTER_NEAREST' },
  { value: 'linear', label: 'INTER_LINEAR' },
  { value: 'area', label: 'INTER_AREA' },
]
const width = ref(213)
const height = ref(140)
const zoom = ref(4)
const images = ref({}) // method -> object URL of the scaled image
const shownWidth = ref(0) // width the shown images were computed for

// Presets used in the report: shrink to 1/3 and enlarge 3 times.
function setFactor(factor) {
  width.value = Math.round(props.input.width * factor)
  height.value = Math.round(props.input.height * factor)
}

function releaseImages() {
  Object.values(images.value).forEach((url) => URL.revokeObjectURL(url))
  images.value = {}
}

async function compare() {
  try {
    const blobs = await Promise.all(
      methods.map((method) => fetchInterpolation(method.value, width.value, height.value)),
    )
    releaseImages()
    shownWidth.value = width.value
    methods.forEach((method, index) => {
      images.value[method.value] = URL.createObjectURL(blobs[index])
    })
    emit('info', `Compared interpolations at ${width.value} × ${height.value} px`)
  } catch (error) {
    emit('error', error)
  }
}

onBeforeUnmount(releaseImages)
</script>

<template>
  <section class="panel">
    <h2>Interpolation comparison (same base image, same target size)</h2>
    <form class="row" @submit.prevent="compare">
      <fieldset class="row" :disabled="disabled">
        <label>Width <input v-model.number="width" type="number" class="number" /></label>
        <label>Height <input v-model.number="height" type="number" class="number" /></label>
        <button type="button" @click="setFactor(1 / 3)">1/3 of base</button>
        <button type="button" @click="setFactor(3)">3 × base</button>
        <button type="submit">Compare</button>
      </fieldset>
      <label>
        Zoom
        <select v-model.number="zoom">
          <option v-for="value in [1, 2, 4, 8]" :key="value" :value="value">{{ value }}×</option>
        </select>
      </label>
    </form>
    <div class="results">
      <figure v-for="method in methods" :key="method.value">
        <figcaption>{{ method.label }}</figcaption>
        <div class="scroll">
          <img
            v-if="images[method.value]"
            :src="images[method.value]"
            :alt="method.label"
            :style="{ width: `${shownWidth * zoom}px` }"
          />
        </div>
      </figure>
    </div>
  </section>
</template>

<style scoped>
.panel {
  background: white;
  border-radius: 6px;
  padding: 12px;
  margin-top: 12px;
}
h2 {
  font-size: 1em;
  margin: 0 0 8px;
}
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
fieldset {
  border: none;
  padding: 0;
  margin: 0;
}
.number {
  width: 6em;
}
.results {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 10px;
}
figure {
  flex: 1 1 240px;
  min-width: 0;
  margin: 0;
}
figcaption {
  font-family: ui-monospace, monospace;
  font-size: 0.9em;
  margin-bottom: 4px;
}
.scroll {
  height: 260px;
  overflow: auto;
  background: #e4e7eb;
  border-radius: 6px;
}
img {
  display: block;
  max-width: none;
  image-rendering: pixelated;
}
</style>
