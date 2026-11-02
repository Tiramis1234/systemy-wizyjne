<script setup>
// Resetting the result and saving it. The result itself comes from the
// geometry parameters (GeometryControls).
import { ref } from 'vue'
import { resultDownloadUrl } from '../api.js'

defineProps({ disabled: Boolean })
const emit = defineEmits(['reset', 'save'])

// Saved on the server; the extension (.png / .jpg) picks the format.
const savePath = ref('output/result.png')
</script>

<template>
  <div class="rows">
    <div class="row">
      <button type="button" :disabled="disabled" @click="emit('reset')">
        Reset (base image, default parameters, no ROI)
      </button>
    </div>
    <form class="row" @submit.prevent="emit('save', savePath)">
      <input v-model="savePath" :disabled="disabled" aria-label="Save path" />
      <button type="submit" :disabled="disabled">Save on server</button>
      <template v-if="!disabled">
        <a :href="resultDownloadUrl('png')" download>Download PNG</a>
        <a :href="resultDownloadUrl('jpg')" download>Download JPG</a>
      </template>
    </form>
  </div>
</template>

<style scoped>
.rows {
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
input {
  flex: 1 1 240px;
  min-width: 0;
}
</style>
