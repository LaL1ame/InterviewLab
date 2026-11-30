<script setup lang="ts">
import { Inbox } from 'lucide-vue-next'

withDefaults(
  defineProps<{
    title: string
    description?: string
    compact?: boolean
  }>(),
  { description: '', compact: false },
)
</script>

<template>
  <div class="empty-state" :class="{ compact }">
    <div class="icon"><Inbox :size="compact ? 20 : 26" :stroke-width="1.6" /></div>
    <strong>{{ title }}</strong>
    <p v-if="description">{{ description }}</p>
    <div class="action">
      <slot name="action" />
    </div>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 46px 20px;
  text-align: center;

  &.compact {
    padding: 26px 16px;
  }
}

.icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  margin-bottom: 12px;
  border-radius: 50%;
  background: $il-surface-alt;
  border: 1px solid $il-border;
  color: $il-text-muted;
}

.compact .icon {
  width: 38px;
  height: 38px;
  margin-bottom: 8px;
}

strong {
  font-size: 14px;
  font-weight: 600;
  color: $il-text-secondary;
}

p {
  margin-top: 5px;
  max-width: 420px;
  font-size: 12.5px;
  color: $il-text-muted;
  line-height: 1.65;
}

.action {
  margin-top: 14px;
}
</style>
