<script setup>
// Histogram equalization. Only edits the parameters; the backend computes.
// The number fields have no min/max on purpose, as in ToneControls: a wrong grid
// reaches the backend, which rejects it with a message.
const equalization = defineModel({ type: Object, required: true })
defineProps({ disabled: Boolean })

// Values must match EqualizationMethod in app/pipeline/image_pipeline.py.
const methods = [
  { value: 'none', label: 'None' },
  { value: 'global', label: 'Global (equalizeHist)' },
  { value: 'clahe', label: 'Adaptive (CLAHE)' },
]
</script>

<template>
  <fieldset class="controls" :disabled="disabled">
    <legend>Histogram equalization</legend>
    <p class="hint">
      Color images: only channel L of the Lab space is processed, a and b are kept. Grayscale
      images are processed directly.
    </p>
    <label>
      Method
      <select v-model="equalization.method">
        <option v-for="method in methods" :key="method.value" :value="method.value">
          {{ method.label }}
        </option>
      </select>
    </label>
    <div v-if="equalization.method === 'clahe'" class="clahe">
      <label>
        clipLimit
        <input v-model.number="equalization.clip_limit" type="range" min="0.5" max="40" step="0.5" />
        <input v-model.number="equalization.clip_limit" type="number" step="0.5" class="number" />
        <span class="hint">range (0; 40]</span>
      </label>
      <label>
        tileGridSize width
        <input v-model.number="equalization.tile_width" type="number" step="1" class="number" />
        <span class="hint">range 1–32</span>
      </label>
      <label>
        height
        <input v-model.number="equalization.tile_height" type="number" step="1" class="number" />
        <span class="hint">range 1–32, not larger than the image</span>
      </label>
    </div>
  </fieldset>
</template>

<style scoped>
.controls {
  border: 1px solid #d0d7de;
  border-radius: 6px;
}
.clahe {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  margin-top: 6px;
}
.clahe label {
  display: flex;
  align-items: center;
  gap: 6px;
}
.number {
  width: 64px;
}
.hint {
  color: #57606a;
  font-size: 0.85em;
  margin: 2px 0;
}
</style>
