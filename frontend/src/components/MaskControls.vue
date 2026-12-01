<script setup>
// Parameters of one mask: the method and its own parameters. Only edits them;
// the backend computes the mask. As in ToneControls, the number fields have no
// min/max: a value out of range reaches the backend, which explains the problem.
const mask = defineModel({ type: Object, required: true })
defineProps({
  legend: String,
  otsuThreshold: Number, // threshold computed by Otsu for this mask, or undefined
})

// Values must match SegmentationMethod / AdaptiveMethod in app/pipeline/segmentation.py.
const methods = [
  { value: 'manual', label: 'Manual threshold' },
  { value: 'otsu', label: 'Otsu (automatic threshold)' },
  { value: 'adaptive', label: 'Adaptive threshold' },
  { value: 'hsv', label: 'HSV range (inRange)' },
]

// Limits match HsvRange in app/core/marker.py (H is degrees / 2).
const hsvFields = [
  { key: 'h_min', label: 'H min' },
  { key: 'h_max', label: 'H max' },
  { key: 's_min', label: 'S min' },
  { key: 's_max', label: 'S max' },
  { key: 'v_min', label: 'V min' },
  { key: 'v_max', label: 'V max' },
]
</script>

<template>
  <fieldset class="controls">
    <legend>{{ legend }}</legend>
    <div class="row">
      <label>
        Method
        <select v-model="mask.method">
          <option v-for="method in methods" :key="method.value" :value="method.value">
            {{ method.label }}
          </option>
        </select>
      </label>
      <label>
        <input v-model="mask.invert" type="checkbox" />
        Invert
      </label>
      <span class="hint">
        {{
          mask.method === 'hsv'
            ? 'Inverted: pixels outside the range.'
            : 'Not inverted: pixels brighter than the threshold. Inverted: darker ones.'
        }}
      </span>
    </div>

    <div v-if="mask.method === 'manual'" class="row">
      <label for="threshold">Threshold</label>
      <input v-model.number="mask.threshold" type="range" min="0" max="255" step="1" />
      <input id="threshold" v-model.number="mask.threshold" type="number" class="number" />
      <span class="hint">range [0; 255], pixel &gt; threshold → 255</span>
    </div>

    <p v-if="mask.method === 'otsu'" class="otsu">
      Computed threshold: <strong>{{ otsuThreshold ?? '–' }}</strong>
      <span class="hint">(minimizes the variance inside the two classes)</span>
    </p>

    <template v-if="mask.method === 'adaptive'">
      <div class="row">
        <label>
          Neighborhood
          <select v-model="mask.adaptive_method">
            <option value="mean">mean</option>
            <option value="gaussian">gaussian</option>
          </select>
        </label>
        <label>
          Block size
          <input v-model.number="mask.block_size" type="number" step="2" class="number" />
        </label>
        <label>
          C
          <input v-model.number="mask.c" type="number" step="1" class="number" />
        </label>
      </div>
      <p class="hint">
        Threshold of each pixel = mean of its block × block neighborhood − C. Block: odd, ≥ 3,
        larger than the objects.
      </p>
    </template>

    <template v-if="mask.method === 'hsv'">
      <div class="row">
        <label v-for="field in hsvFields" :key="field.key">
          {{ field.label }}
          <input v-model.number="mask.hsv[field.key]" type="number" class="number" />
        </label>
      </div>
      <p class="hint">
        H is degrees / 2 (0–179). H min &gt; H max = a range through 0 (red, e.g. 170–10): two
        inRange masks joined with OR.
      </p>
    </template>
  </fieldset>
</template>

<style scoped>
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
.number {
  width: 5em;
}
.otsu {
  margin: 4px 0;
}
.hint {
  color: #57606a;
  font-size: 0.85em;
  margin: 2px 0;
}
</style>
