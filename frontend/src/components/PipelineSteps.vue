<script setup>
// Explains the result: which steps ran, in which order, and the size after each.
defineProps({
  input: Object, // ImageInfo of the base image or null
  steps: Array, // [{ name, width, height }]
})
</script>

<template>
  <ol v-if="input" class="steps">
    <li>base image: {{ input.width }} × {{ input.height }} px</li>
    <li v-for="(step, index) in steps" :key="index">
      {{ step.name }}: {{ step.width }} × {{ step.height }} px
    </li>
    <li v-if="steps.length === 0" class="none">no steps: result = base image</li>
  </ol>
</template>

<style scoped>
.steps {
  margin: 8px 0 0;
  padding-left: 20px;
  font-size: 0.9em;
  font-family: ui-monospace, monospace;
}
.none {
  color: #57606a;
}
</style>
