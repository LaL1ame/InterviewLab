<script setup lang="ts">
import { computed } from 'vue'
import { STATUS_META } from '@/constants'

const props = defineProps<{ status: string }>()
const meta = computed(
  () => STATUS_META[props.status] ?? { label: props.status, tone: '' },
)
</script>

<template>
  <span class="il-tag" :class="meta.tone">{{ meta.label }}</span>
</template>
