<script setup>
// Previews of the color channels. Ranges and values come from the backend, which also
// says how a preview differs from the real data (only H is scaled for display).
import { computed, ref, watch } from 'vue'
import * as api from '../api.js'

const props = defineProps({
  disabled: Boolean,
  inputVersion: Number,
  resultVersion: Number,
})
const emit = defineEmits(['error'])

const HSV = ['h', 's', 'v']
const source = ref('input') // 'input' | 'result'
const channels = ref([])
const version = computed(() =>
  source.value === 'input' ? props.inputVersion : props.resultVersion,
)

const groups = computed(() => [
  { name: 'Grayscale and BGR', items: channels.value.filter((c) => !HSV.includes(c.channel)) },
  { name: 'HSV (COLOR_BGR2HSV, uint8)', items: channels.value.filter((c) => HSV.includes(c.channel)) },
])

watch(
  [source, version, () => props.disabled],
  async () => {
    if (props.disabled) return
    try {
      channels.value = await api.getChannels(source.value)
    } catch (error) {
      emit('error', error)
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="channels">
    <h2>Color channels</h2>
    <label>
      Show channels of
      <select v-model="source" :disabled="disabled">
        <option value="input">input</option>
        <option value="result">result</option>
      </select>
    </label>
    <p v-if="channels.length === 1" class="hint">This image has one channel, so only gray is shown.</p>
    <template v-for="group in groups" :key="group.name">
      <template v-if="group.items.length">
        <h3>{{ group.name }}</h3>
        <div class="grid">
          <figure v-for="item in group.items" :key="item.channel">
            <img :src="api.channelImageUrl(source, item.channel, version)" :alt="item.label" />
            <figcaption>
              <strong>{{ item.label }}</strong>
              <span>{{ item.meaning }}</span>
              <span>Data range: {{ item.range_min }}–{{ item.range_max }}</span>
              <span>
                In this image: min {{ item.min }}, max {{ item.max }}, mean
                {{ item.mean.toFixed(1) }}
              </span>
              <span class="note">{{ item.preview_note }}</span>
            </figcaption>
          </figure>
        </div>
      </template>
    </template>
  </section>
</template>

<style scoped>
.channels {
  background: white;
  border-radius: 6px;
  padding: 12px;
  margin-top: 12px;
}
h2 {
  font-size: 1.1em;
  margin: 0 0 8px;
}
h3 {
  font-size: 0.95em;
  margin: 12px 0 6px;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
}
figure {
  margin: 0;
}
img {
  width: 100%;
  display: block;
  border-radius: 4px;
}
figcaption {
  display: flex;
  flex-direction: column;
  font-size: 0.8em;
  margin-top: 4px;
}
.note,
.hint {
  color: #57606a;
}
</style>
