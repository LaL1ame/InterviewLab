import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api, ApiError } from '@/api'
import type { Health, Settings } from '@/types'

export const useSettingsStore = defineStore('settings', () => {
  const settings = ref<Settings | null>(null)
  const health = ref<Health | null>(null)
  const loading = ref(false)
  const error = ref('')

  const llmReady = computed(() => Boolean(health.value?.llm_configured))

  async function load(): Promise<void> {
    loading.value = true
    error.value = ''
    try {
      const [settingsData, healthData] = await Promise.all([api.getSettings(), api.health()])
      settings.value = settingsData
      health.value = healthData
    } catch (err) {
      error.value = err instanceof ApiError ? err.message : '加载设置失败'
    } finally {
      loading.value = false
    }
  }

  async function refreshHealth(): Promise<void> {
    try {
      health.value = await api.health()
    } catch {
      // sidebar indicator is non-critical
    }
  }

  function apply(next: Settings): void {
    settings.value = next
  }

  return { settings, health, loading, error, llmReady, load, refreshHealth, apply }
})
