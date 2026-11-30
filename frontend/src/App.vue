<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { History, LayoutDashboard, PlusCircle, Settings as SettingsIcon } from 'lucide-vue-next'
import { useSettingsStore } from '@/stores/settings'

const route = useRoute()
const store = useSettingsStore()

const nav = [
  { to: '/dashboard', label: '工作台', icon: LayoutDashboard },
  { to: '/interviews/new', label: '新建面试', icon: PlusCircle },
  { to: '/history', label: '历史记录', icon: History },
  { to: '/settings', label: '设置', icon: SettingsIcon },
]

const activePath = computed(() => {
  if (route.path === '/interviews/new') return '/interviews/new'
  if (route.path === '/history') return '/history'
  if (route.path === '/settings') return '/settings'
  if (route.path.startsWith('/interviews')) return ''
  return '/dashboard'
})

const llmLabel = computed(() => {
  if (!store.health) return '检测中…'
  return store.llmReady ? 'LLM 已配置' : 'LLM 未配置'
})

onMounted(() => {
  void store.load()
})
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <router-link to="/dashboard" class="brand">
        <div class="brand-mark">IL</div>
        <div class="brand-text">
          <strong>InterviewLab</strong>
          <small>AI 模拟面试工作台</small>
        </div>
      </router-link>

      <nav class="nav">
        <router-link
          v-for="item in nav"
          :key="item.to"
          :to="item.to"
          class="nav-item"
          :class="{ active: activePath === item.to }"
        >
          <component :is="item.icon" :size="17" :stroke-width="1.9" />
          <span>{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="sidebar-foot">
        <router-link to="/settings" class="llm-status" :class="{ ready: store.llmReady }">
          <span class="dot"></span>
          <div>
            <small>模型服务</small>
            <b>{{ llmLabel }}</b>
          </div>
        </router-link>
        <p class="version">v0.1.0 · 数据保存在本地</p>
      </div>
    </aside>

    <main class="main">
      <router-view />
    </main>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.shell {
  display: flex;
  min-height: 100vh;
  background: $il-bg;
}

.sidebar {
  position: sticky;
  top: 0;
  display: flex;
  flex-direction: column;
  width: 236px;
  flex: 0 0 236px;
  height: 100vh;
  padding: 22px 16px;
  background: $il-surface;
  border-right: 1px solid $il-border;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 8px 20px;
  color: $il-text;
}

.brand-mark {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: $il-brand;
  color: #fff;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.4px;
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.3;

  strong {
    font-size: 15px;
    letter-spacing: 0.1px;
  }
  small {
    font-size: 11.5px;
    color: $il-text-muted;
  }
}

.nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 10px;
  border-radius: 8px;
  color: $il-text-secondary;
  font-size: 13.5px;
  transition: background 0.15s ease, color 0.15s ease;

  &:hover {
    background: #f5f7fa;
    color: $il-text;
  }

  &.active {
    background: $il-brand-soft;
    color: $il-brand;
    font-weight: 600;
  }
}

.sidebar-foot {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.llm-status {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 11px;
  border: 1px solid $il-border;
  border-radius: 9px;
  background: $il-surface-alt;
  color: $il-text;

  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #d97706;
    flex: 0 0 8px;
  }

  &.ready .dot {
    background: #16a34a;
  }

  div {
    display: flex;
    flex-direction: column;
    line-height: 1.35;
  }

  small {
    color: $il-text-muted;
    font-size: 11px;
  }
  b {
    font-size: 12.5px;
    font-weight: 500;
  }
}

.version {
  padding: 0 10px;
  font-size: 11px;
  color: $il-text-muted;
  line-height: 1.5;
}

.main {
  flex: 1;
  min-width: 0;
}
</style>
