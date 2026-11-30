<script setup lang="ts">
import { computed } from 'vue'
import { DIMENSION_LABELS, DIMENSION_ORDER } from '@/constants'

const props = defineProps<{ dimensions: Record<string, number>; max?: number }>()

const rows = computed(() =>
  DIMENSION_ORDER.map((key) => ({
    key,
    label: DIMENSION_LABELS[key],
    value: Math.round(props.dimensions[key] ?? 0),
  })),
)

const show = computed(() => Object.keys(props.dimensions ?? {}).length > 0)
</script>

<template>
  <div v-if="show" class="dim-bars">
    <div v-for="row in rows" :key="row.key" class="row">
      <span class="label">{{ row.label }}</span>
      <div class="track">
        <div class="fill" :style="{ width: `${Math.min(100, Math.max(0, row.value))}%` }"></div>
      </div>
      <b class="value">{{ row.value }}</b>
    </div>
  </div>
  <div v-else class="empty">完成第一场面试后将生成能力维度数据。</div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.dim-bars {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.row {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 12.5px;
}

.label {
  width: 68px;
  flex: 0 0 68px;
  color: $il-text-secondary;
}

.track {
  flex: 1;
  height: 7px;
  border-radius: 4px;
  background: #eef0f3;
  overflow: hidden;
}

.fill {
  height: 100%;
  border-radius: 4px;
  background: $il-brand;
  transition: width 0.5s ease;
}

.value {
  width: 30px;
  text-align: right;
  font-weight: 600;
  color: $il-text;
  font-variant-numeric: tabular-nums;
}

.empty {
  padding: 22px 0;
  font-size: 12.5px;
  color: $il-text-muted;
  text-align: center;
}
</style>
