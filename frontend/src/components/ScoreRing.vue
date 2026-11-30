<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{ score: number | null; size?: number; stroke?: number; caption?: string }>(),
  { size: 122, stroke: 10, caption: '综合评分' },
)

const radius = computed(() => (props.size - props.stroke) / 2)
const circumference = computed(() => 2 * Math.PI * radius.value)
const safeScore = computed(() => Math.min(100, Math.max(0, props.score ?? 0)))
const offset = computed(() => circumference.value * (1 - safeScore.value / 100))
const color = computed(() => {
  if (props.score === null) return '#cbd2dc'
  if (safeScore.value >= 80) return '#15803d'
  if (safeScore.value >= 60) return '#b45309'
  return '#b91c1c'
})
</script>

<template>
  <div class="score-ring" :style="{ width: `${size}px`, height: `${size}px` }">
    <svg :width="size" :height="size" class="ring">
      <circle
        :cx="size / 2"
        :cy="size / 2"
        :r="radius"
        fill="none"
        stroke="#eef0f3"
        :stroke-width="stroke"
      />
      <circle
        v-if="score !== null"
        :cx="size / 2"
        :cy="size / 2"
        :r="radius"
        fill="none"
        :stroke="color"
        :stroke-width="stroke"
        stroke-linecap="round"
        :stroke-dasharray="circumference"
        :stroke-dashoffset="offset"
        :transform="`rotate(-90 ${size / 2} ${size / 2})`"
        class="progress"
      />
    </svg>
    <div class="value">
      <strong :style="{ color }">{{ score ?? '—' }}</strong>
      <small>{{ caption }}</small>
    </div>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.score-ring {
  position: relative;
  flex-shrink: 0;
}

.ring {
  display: block;
}

.progress {
  transition: stroke-dashoffset 0.6s ease;
}

.value {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  line-height: 1.15;

  strong {
    font-size: 28px;
    font-weight: 650;
    letter-spacing: -0.5px;
  }

  small {
    margin-top: 3px;
    font-size: 11px;
    color: $il-text-muted;
  }
}
</style>
