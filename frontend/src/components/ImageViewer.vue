<script setup>
// Shows one image with its info. With "selectable" the user can drag a
// rectangle (ROI) on it; the rectangle is reported in image pixels.
import { computed, ref } from 'vue'
import { previewToImage, rectFromPoints } from '../roi.js'
import ImageInfo from './ImageInfo.vue'

const props = defineProps({
  title: String,
  src: String, // null when there is no image yet
  info: Object,
  selectable: Boolean,
  roi: Object, // { x, y, width, height } in image pixels, or null
})
const emit = defineEmits(['select-roi'])

const img = ref(null)
const dragStart = ref(null) // image point where the drag started
const dragRoi = ref(null) // rectangle while dragging, before it is reported

function toImagePoint(event) {
  const natural = { width: img.value.naturalWidth, height: img.value.naturalHeight }
  return previewToImage(event.clientX, event.clientY, img.value.getBoundingClientRect(), natural)
}

function onPointerDown(event) {
  if (!props.selectable) return
  // Capture: the drag keeps being tracked even when the mouse leaves the image.
  event.currentTarget.setPointerCapture(event.pointerId)
  dragStart.value = toImagePoint(event)
  dragRoi.value = rectFromPoints(dragStart.value, dragStart.value)
}

function onPointerMove(event) {
  if (!dragStart.value) return
  dragRoi.value = rectFromPoints(dragStart.value, toImagePoint(event))
}

function onPointerUp() {
  if (!dragStart.value) return
  emit('select-roi', dragRoi.value)
  dragStart.value = null
  dragRoi.value = null
}

// The rectangle is drawn in percent of the image size, so it stays in place
// whatever size the preview has on screen.
const overlayStyle = computed(() => {
  const shown = dragRoi.value ?? props.roi
  if (!shown || !img.value || !props.info) return null
  const { width, height } = props.info
  return {
    left: `${(shown.x / width) * 100}%`,
    top: `${(shown.y / height) * 100}%`,
    width: `${(shown.width / width) * 100}%`,
    height: `${(shown.height / height) * 100}%`,
  }
})
</script>

<template>
  <section class="viewer">
    <h2>{{ title }}</h2>
    <div class="frame">
      <div
        v-if="src"
        class="picture"
        :class="{ selectable }"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
      >
        <img ref="img" :src="src" :alt="title" draggable="false" />
        <div v-if="overlayStyle" class="roi" :style="overlayStyle"></div>
      </div>
      <span v-else class="empty">No image</span>
    </div>
    <ImageInfo :info="info" />
  </section>
</template>

<style scoped>
.viewer {
  flex: 1 1 320px;
  min-width: 0;
}
h2 {
  font-size: 1em;
  margin: 0 0 6px;
}
.frame {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
  background: #e4e7eb;
  border-radius: 6px;
  overflow: hidden;
}
/* Shrinks to the size of the image, so the ROI overlay matches it exactly. */
.picture {
  position: relative;
  display: flex;
  max-width: 100%;
}
.picture.selectable {
  cursor: crosshair;
  touch-action: none;
}
img {
  max-width: 100%;
  max-height: 60vh;
  display: block;
  user-select: none;
}
.roi {
  position: absolute;
  border: 2px dashed #ffd400;
  box-shadow: 0 0 0 1px #1f2328;
  box-sizing: border-box;
  pointer-events: none;
}
.empty {
  color: #57606a;
}
</style>
