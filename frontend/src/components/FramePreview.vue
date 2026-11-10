<script setup>
// Shows a frame given as a Blob; frees the previous object URL to avoid memory leaks.
// With "pickable" a click on the frame emits "pick" with the clicked image pixel.
import { onBeforeUnmount, ref, watch } from 'vue'
import { previewToImage } from '../roi.js'

const props = defineProps({ frame: Blob, alt: String, pickable: Boolean })
const emit = defineEmits(['pick'])
const url = ref(null)

function onClick(event) {
  if (!props.pickable) return
  const img = event.target
  const natural = { width: img.naturalWidth, height: img.naturalHeight }
  const point = previewToImage(event.clientX, event.clientY, img.getBoundingClientRect(), natural)
  // previewToImage allows x = width (the far edge of a drag); a pixel index ends at width - 1.
  emit('pick', {
    x: Math.min(point.x, natural.width - 1),
    y: Math.min(point.y, natural.height - 1),
  })
}

watch(
  () => props.frame,
  (frame) => {
    if (url.value) URL.revokeObjectURL(url.value)
    url.value = frame ? URL.createObjectURL(frame) : null
  },
)

onBeforeUnmount(() => {
  if (url.value) URL.revokeObjectURL(url.value)
})
</script>

<template>
  <div class="frame">
    <img v-if="url" :src="url" :alt="alt" :class="{ pickable }" @click="onClick" />
    <span v-else class="empty">No frame</span>
  </div>
</template>

<style scoped>
.frame {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 160px;
  background: #e4e7eb;
  border-radius: 6px;
  overflow: hidden;
}
img {
  max-width: 100%;
  max-height: 45vh;
  display: block;
}
.pickable {
  cursor: crosshair;
}
.empty {
  color: #57606a;
}
</style>
