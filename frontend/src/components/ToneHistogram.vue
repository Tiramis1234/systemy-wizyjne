<script setup>
// One 256-bin histogram with labelled axes. The vertical scale comes from outside,
// so all compared charts use the same one. Values are computed by the backend.
import { computed } from 'vue'

const props = defineProps({
  values: Array, // percent of pixels per intensity value
  yMax: Number, // percent at the top of the vertical axis
  color: String,
  legend: String,
})

// Drawing area inside the SVG; the margins leave room for the axis labels.
const WIDTH = 340
const HEIGHT = 170
const LEFT = 46
const RIGHT = 8
const TOP = 8
const BOTTOM = 34
const plotWidth = WIDTH - LEFT - RIGHT
const plotHeight = HEIGHT - TOP - BOTTOM
const bottomY = TOP + plotHeight

const LAST_VALUE = 255
const X_TICKS = [0, 64, 128, 192, 255]

const xOf = (value) => LEFT + (value / LAST_VALUE) * plotWidth
const yOf = (percent) => bottomY - (percent / props.yMax) * plotHeight

const yTicks = computed(() => [0, props.yMax / 2, props.yMax])

// A closed outline: along the bottom axis and over the top of every bar.
const outline = computed(() => {
  const points = props.values.map((percent, value) => `${xOf(value)},${yOf(percent)}`)
  return `${xOf(0)},${bottomY} ${points.join(' ')} ${xOf(LAST_VALUE)},${bottomY}`
})
</script>

<template>
  <svg :viewBox="`0 0 ${WIDTH} ${HEIGHT}`" class="chart" role="img" :aria-label="legend">
    <line
      v-for="tick in yTicks"
      :key="`grid-${tick}`"
      :x1="LEFT"
      :x2="WIDTH - RIGHT"
      :y1="yOf(tick)"
      :y2="yOf(tick)"
      class="grid"
    />
    <polygon :points="outline" :fill="color" fill-opacity="0.45" :stroke="color" stroke-width="0.6" />
    <line :x1="LEFT" :x2="LEFT" :y1="TOP" :y2="bottomY" class="axis" />
    <line :x1="LEFT" :x2="WIDTH - RIGHT" :y1="bottomY" :y2="bottomY" class="axis" />

    <text
      v-for="tick in X_TICKS"
      :key="`x-${tick}`"
      :x="xOf(tick)"
      :y="bottomY + 11"
      text-anchor="middle"
    >
      {{ tick }}
    </text>
    <text v-for="tick in yTicks" :key="`y-${tick}`" :x="LEFT - 4" :y="yOf(tick) + 3" text-anchor="end">
      {{ tick.toFixed(1) }}
    </text>

    <text :x="LEFT + plotWidth / 2" :y="HEIGHT - 4" text-anchor="middle">Intensity value</text>
    <text :transform="`translate(10 ${TOP + plotHeight / 2}) rotate(-90)`" text-anchor="middle">
      Share of pixels [%]
    </text>

    <rect :x="WIDTH - RIGHT - 92" :y="TOP + 2" width="10" height="10" :fill="color" />
    <text :x="WIDTH - RIGHT - 78" :y="TOP + 11">{{ legend }}</text>
  </svg>
</template>

<style scoped>
.chart {
  width: 100%;
  display: block;
}
text {
  font-size: 9px;
  fill: #1f2328;
}
.axis {
  stroke: #1f2328;
  stroke-width: 0.8;
}
.grid {
  stroke: #d0d7de;
  stroke-width: 0.5;
}
</style>
