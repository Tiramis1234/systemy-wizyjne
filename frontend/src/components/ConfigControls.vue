<script setup>
// Saving the parameters of the current result to a JSON file on the server
// and loading them back.
import { ref } from 'vue'

defineProps({ disabled: Boolean })
const emit = defineEmits(['save', 'load'])

// config/ is created by the backend at startup (app/settings.py CONFIG_DIR).
const path = ref('config/geometry.json')
</script>

<template>
  <div class="row">
    <input v-model="path" aria-label="Configuration path" />
    <button type="button" :disabled="disabled" @click="emit('save', path)">
      Save parameters
    </button>
    <button type="button" @click="emit('load', path)">Load parameters</button>
  </div>
</template>

<style scoped>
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
