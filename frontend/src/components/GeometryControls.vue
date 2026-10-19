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
label {
  display: flex;
  gap: 6px;
  align-items: center;
}
</style>
