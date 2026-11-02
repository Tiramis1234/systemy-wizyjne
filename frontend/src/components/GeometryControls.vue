<script setup>
// Form for the geometry pipeline parameters. It only edits the object;
// App.vue sends it to the backend, which does all the processing.
import { watch } from 'vue'

const params = defineModel({ type: Object, required: true })
const props = defineProps({
  disabled: Boolean,
  input: Object, // ImageInfo of the base image, used to prefill the target size
})

// Values must match app/core/geometry.py (FlipMode, QuarterTurn, CanvasMode,
// ScaleMode, Interpolation).
const flipModes = [
  { value: 'none', label: 'None' },
  { value: 'horizontal', label: 'Horizontal (left ↔ right)' },
  { value: 'vertical', label: 'Vertical (top ↔ bottom)' },
  { value: 'both', label: 'Both' },
]
const quarterTurns = [0, 90, 180, 270]
const canvasModes = [
  { value: 'same', label: 'input size (corners cut off)' },
  { value: 'expanded', label: 'expanded (whole image fits)' },
]
const interpolations = [
  { value: 'nearest', label: 'Nearest (INTER_NEAREST)' },
  { value: 'linear', label: 'Linear (INTER_LINEAR)' },
  { value: 'area', label: 'Area (INTER_AREA)' },
]

// Typing ROI values by hand starts from the whole image.
function enterRoiManually() {
  params.value.roi = { x: 0, y: 0, width: props.input.width, height: props.input.height }
}

// Switching to "size" mode starts from the base image size, so the user only
// edits the numbers instead of typing both from scratch.
watch(
  () => params.value.scale.mode,
  (mode) => {
    if (mode !== 'size' || !props.input) return
    params.value.scale.width ??= props.input.width
    params.value.scale.height ??= props.input.height
  },
)
</script>

<template>
  <fieldset class="controls" :disabled="disabled">
    <legend>Geometry (applied in this order)</legend>
    <div v-if="params.roi" class="roi">
      ROI (image px):
      <label>x <input v-model.number="params.roi.x" type="number" class="number" /></label>
      <label>y <input v-model.number="params.roi.y" type="number" class="number" /></label>
      <label>
        width <input v-model.number="params.roi.width" type="number" class="number" />
      </label>
      <label>
        height <input v-model.number="params.roi.height" type="number" class="number" />
      </label>
      <button type="button" @click="params.roi = null">Clear ROI</button>
    </div>
    <div v-else class="roi">
      ROI: whole image (drag on the input preview to select one)
      <button type="button" :disabled="!input" @click="enterRoiManually">Enter manually</button>
    </div>
    <label>
      Flip
      <select v-model="params.flip">
        <option v-for="mode in flipModes" :key="mode.value" :value="mode.value">
          {{ mode.label }}
        </option>
      </select>
    </label>
    <label>
      Rotate clockwise
      <select v-model.number="params.quarter_turn">
        <option v-for="turn in quarterTurns" :key="turn" :value="turn">{{ turn }}°</option>
      </select>
    </label>
    <label>
      Rotate by angle (° clockwise)
      <input v-model.number="params.rotation.angle" type="range" min="-360" max="360" step="1" />
      <input
        v-model.number="params.rotation.angle"
        type="number"
        min="-360"
        max="360"
        step="0.5"
        class="number"
      />
    </label>
    <label>
      Canvas
      <select v-model="params.rotation.canvas">
        <option v-for="mode in canvasModes" :key="mode.value" :value="mode.value">
          {{ mode.label }}
        </option>
      </select>
    </label>
    <label>
      Background
      <input v-model="params.background" type="color" />
    </label>
    <label>
      Scale
      <select v-model="params.scale.mode">
        <option value="factor">by factor</option>
        <option value="size">to width × height</option>
      </select>
    </label>
    <label v-if="params.scale.mode === 'factor'">
      Factor
      <input v-model.number="params.scale.factor" type="number" step="0.1" class="number" />
    </label>
    <template v-else>
      <label>
        Width
        <input v-model.number="params.scale.width" type="number" step="1" class="number" />
      </label>
      <label>
        Height
        <input v-model.number="params.scale.height" type="number" step="1" class="number" />
      </label>
    </template>
    <label>
      Interpolation
      <select v-model="params.scale.interpolation">
        <option v-for="item in interpolations" :key="item.value" :value="item.value">
          {{ item.label }}
        </option>
      </select>
    </label>
    <label>
      Shift x (px, + right)
      <input v-model.number="params.translation.dx" type="number" step="1" class="number" />
    </label>
    <label>
      Shift y (px, + down)
      <input v-model.number="params.translation.dy" type="number" step="1" class="number" />
    </label>
    <label class="check">
      <input v-model="params.grayscale" type="checkbox" />
      Grayscale (after geometry)
    </label>
  </fieldset>
</template>

<style scoped>
.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  align-items: center;
  border: 1px solid #d0d7de;
  border-radius: 6px;
  margin: 0;
}
.roi {
  flex-basis: 100%;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.number {
  width: 6em;
}
label {
  display: flex;
  gap: 6px;
  align-items: center;
}
</style>
