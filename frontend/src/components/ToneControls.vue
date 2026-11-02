<script setup>
// Brightness, contrast and gamma. Only edits the parameters; the backend computes.
// The number fields have no min/max on purpose: a value out of range goes to the
// backend, which rejects it with a message, and the last good result stays.
const tone = defineModel({ type: Object, required: true })
defineProps({ disabled: Boolean })

// Slider ends match app/pipeline/image_pipeline.py (ToneParams). Gamma cannot reach 0
// on the slider, because 0 is not a valid value.
const fields = [
  { key: 'gamma', label: 'Gamma γ', range: '(0; 5]', min: 0.1, max: 5, step: 0.05 },
  { key: 'contrast', label: 'Contrast α', range: '[0; 3]', min: 0, max: 3, step: 0.05 },
  { key: 'brightness', label: 'Brightness β', range: '[-255; 255]', min: -255, max: 255, step: 1 },
]
</script>

<template>
  <fieldset class="controls" :disabled="disabled">
    <legend>Tonal correction</legend>
    <p class="formula">O = α · 255 · (I / 255)^γ + β, then clipped to 0–255</p>
    <p class="hint">
      Order: gamma → contrast → brightness. γ &lt; 1 brightens, γ &gt; 1 darkens, γ = 1 changes
      nothing.
    </p>
    <div v-for="field in fields" :key="field.key" class="row">
      <label :for="`tone-${field.key}`">{{ field.label }}</label>
      <input
        v-model.number="tone[field.key]"
        type="range"
        :min="field.min"
        :max="field.max"
        :step="field.step"
      />
      <input
        :id="`tone-${field.key}`"
        v-model.number="tone[field.key]"
        type="number"
        :step="field.step"
        class="number"
      />
      <span class="hint">range {{ field.range }}</span>
    </div>
  </fieldset>
</template>

<style scoped>
.controls {
  border: 1px solid #d0d7de;
  border-radius: 6px;
}
.row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 4px;
}
.row label {
  width: 100px;
}
.number {
  width: 72px;
}
.formula {
  font-family: ui-monospace, monospace;
  margin: 0;
}
.hint {
  color: #57606a;
  font-size: 0.85em;
  margin: 2px 0;
}
</style>
