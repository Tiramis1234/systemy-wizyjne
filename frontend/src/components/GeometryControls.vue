<script setup>
// Form for the geometry pipeline parameters. It only edits the object;
// App.vue sends it to the backend, which does all the processing.
const params = defineModel({ type: Object, required: true })
defineProps({ disabled: Boolean })

// Values must match app/core/geometry.py (FlipMode, QuarterTurn).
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
</script>

<template>
  <fieldset class="controls" :disabled="disabled">
    <legend>Geometry (applied in this order)</legend>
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
    <label class="check">
      <input v-model="params.grayscale" type="checkbox" />
      Grayscale (last step)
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
.number {
  width: 6em;
}
label {
  display: flex;
  gap: 6px;
  align-items: center;
}
</style>
