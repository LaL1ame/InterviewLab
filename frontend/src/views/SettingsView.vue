<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Database,
  HardDrive,
  Loader2,
  PlugZap,
  RefreshCw,
  Save,
  ShieldCheck,
  Trash2,
} from 'lucide-vue-next'
import { api, ApiError } from '@/api'
import PageHeader from '@/components/PageHeader.vue'
import { DIFFICULTY_OPTIONS, STYLE_OPTIONS } from '@/constants'
import { useSettingsStore } from '@/stores/settings'
import type { DataStats, TestLlmResult } from '@/types'
import { formatBytes, formatDateTime } from '@/utils/format'

const store = useSettingsStore()

const llmForm = reactive({
  base_url: '',
  api_key: '',
  model: '',
  temperature: 0.7,
})
const hasKey = ref(false)
const maskedKey = ref('')

const defaults = reactive({
  difficulty: 'mid',
  style: 'standard',
  total_questions: 8,
  auto_speak: true,
  speech_rate: 1,
  voice_mode: 'text' as 'text' | 'voice',
  follow_up_limit: 2,
  max_follow_up_depth: 2,
})

const savingLlm = ref(false)
const savingDefaults = ref(false)
const testing = ref(false)
const testResult = ref<TestLlmResult | null>(null)
const testError = ref('')
const stats = ref<DataStats | null>(null)
const statsLoading = ref(false)

function populate(): void {
  const settings = store.settings
  if (!settings) return
  llmForm.base_url = settings.llm.base_url
  llmForm.model = settings.llm.model
  llmForm.temperature = settings.llm.temperature
  llmForm.api_key = ''
  hasKey.value = settings.llm.has_api_key
  maskedKey.value = settings.llm.api_key_masked
  Object.assign(defaults, settings.interview)
}

async function loadStats(): Promise<void> {
  statsLoading.value = true
  try {
    stats.value = await api.dataStats()
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '加载数据统计失败')
  } finally {
    statsLoading.value = false
  }
}

onMounted(async () => {
  await store.load()
  populate()
  await loadStats()
})

async function saveLlm(): Promise<void> {
  if (!llmForm.base_url.trim() || !llmForm.model.trim()) {
    ElMessage.warning('请填写 API Base URL 与模型名称')
    return
  }
  savingLlm.value = true
  try {
    const next = await api.saveSettings({
      llm: {
        base_url: llmForm.base_url.trim(),
        model: llmForm.model.trim(),
        temperature: llmForm.temperature,
        ...(llmForm.api_key.trim() ? { api_key: llmForm.api_key.trim() } : {}),
      },
    })
    store.apply(next)
    await store.refreshHealth()
    populate()
    ElMessage.success('LLM 配置已保存')
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '保存失败')
  } finally {
    savingLlm.value = false
  }
}

async function testConnection(): Promise<void> {
  if (!llmForm.base_url.trim() || !llmForm.model.trim()) {
    ElMessage.warning('请先填写 Base URL 与模型名称')
    return
  }
  testing.value = true
  testResult.value = null
  testError.value = ''
  try {
    testResult.value = await api.testLlm({
      base_url: llmForm.base_url.trim(),
      model: llmForm.model.trim(),
      ...(llmForm.api_key.trim() ? { api_key: llmForm.api_key.trim() } : {}),
    })
  } catch (err) {
    testError.value = err instanceof ApiError ? err.message : '测试失败'
  } finally {
    testing.value = false
  }
}

async function clearApiKey(): Promise<void> {
  try {
    await ElMessageBox.confirm('清除后需要重新填写 API Key 才能调用模型。', '清除 API Key', {
      type: 'warning',
      confirmButtonText: '清除',
    })
  } catch {
    return
  }
  try {
    const next = await api.saveSettings({ clear_api_key: true })
    store.apply(next)
    await store.refreshHealth()
    populate()
    ElMessage.success('API Key 已清除')
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '清除失败')
  }
}

async function saveDefaults(): Promise<void> {
  savingDefaults.value = true
  try {
    const next = await api.saveSettings({ interview: { ...defaults } })
    store.apply(next)
    populate()
    ElMessage.success('面试默认配置已保存')
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '保存失败')
  } finally {
    savingDefaults.value = false
  }
}

async function clearInterviews(): Promise<void> {
  try {
    await ElMessageBox.confirm(
      '将删除全部面试会话、对话、评估与报告。该操作不可恢复,建议先导出重要报告。',
      '清除全部面试记录',
      { type: 'warning', confirmButtonText: '全部删除' },
    )
  } catch {
    return
  }
  try {
    const result = await api.clearInterviews()
    ElMessage.success(`已删除 ${result.deleted} 场面试记录`)
    await loadStats()
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '清除失败')
  }
}

async function clearResumes(): Promise<void> {
  try {
    await ElMessageBox.confirm(
      '将删除全部简历文件与解析文本。历史面试记录会保留,但不再关联简历。',
      '删除全部简历文件',
      { type: 'warning', confirmButtonText: '全部删除' },
    )
  } catch {
    return
  }
  try {
    const result = await api.clearResumes()
    ElMessage.success(`已删除 ${result.deleted} 份简历`)
    await loadStats()
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '删除失败')
  }
}
</script>

<template>
  <div class="page settings-page">
    <PageHeader
      eyebrow="Settings"
      title="设置"
      description="配置模型服务、面试默认参数与本地数据。所有配置只保存在本机。"
    >
      <template #actions>
        <el-button @click="loadStats"><RefreshCw :size="14" class="btn-icon" /> 刷新数据</el-button>
      </template>
    </PageHeader>

    <section class="card">
      <div class="card-head">
        <div class="head-icon"><PlugZap :size="17" /></div>
        <div>
          <div class="section-title">LLM 配置</div>
          <p class="section-note">
            兼容 OpenAI Chat Completions 接口。DeepSeek 填 https://api.deepseek.com;本地 Ollama 填
            http://127.0.0.1:11434/v1。
          </p>
        </div>
        <span class="il-tag" :class="store.llmReady ? 'is-success' : 'is-warning'">
          {{ store.llmReady ? '可用' : '未配置' }}
        </span>
      </div>

      <div class="field-grid two">
        <label class="field span-2">
          <span>API Base URL</span>
          <el-input
            v-model="llmForm.base_url"
            placeholder="https://api.deepseek.com"
            autocomplete="off"
          />
        </label>
        <label class="field">
          <span>API Key</span>
          <el-input
            v-model="llmForm.api_key"
            type="password"
            show-password
            autocomplete="new-password"
            :placeholder="hasKey ? `已保存 ${maskedKey},留空保持不变` : 'sk-...'"
          />
        </label>
        <label class="field">
          <span>模型名称</span>
          <el-input v-model="llmForm.model" placeholder="deepseek-chat" autocomplete="off" />
        </label>
      </div>

      <div class="field temp-field">
        <span>Temperature <em>{{ llmForm.temperature.toFixed(1) }}</em></span>
        <el-slider v-model="llmForm.temperature" :min="0" :max="2" :step="0.1" />
        <small>数值越低越稳定,面试评估建议 0.3-0.7。</small>
      </div>

      <div class="form-actions">
        <el-button :loading="testing" @click="testConnection">
          <Loader2 v-if="testing" :size="14" class="btn-icon spin" />
          <span v-else class="btn-icon-wrap"><ShieldCheck :size="14" /></span>
          测试连接
        </el-button>
        <el-button type="primary" :loading="savingLlm" @click="saveLlm">
          <Save :size="14" class="btn-icon" /> 保存配置
        </el-button>
        <el-button link type="danger" :disabled="!hasKey" @click="clearApiKey">
          清除 API Key
        </el-button>
        <span class="key-state">
          {{ hasKey ? `当前 Key:${maskedKey}` : '尚未保存 API Key' }}
        </span>
      </div>

      <el-alert
        v-if="testResult"
        :type="testResult.ok ? 'success' : 'error'"
        :closable="true"
        show-icon
        class="test-alert"
        @close="testResult = null"
      >
        <template #title>
          {{ testResult.ok ? `连接成功,耗时 ${testResult.latency_ms} ms` : '连接失败' }}
        </template>
        {{ testResult.message }}
      </el-alert>
      <el-alert
        v-if="testError"
        type="error"
        :title="testError"
        :closable="true"
        show-icon
        class="test-alert"
        @close="testError = ''"
      />

      <p class="security-note">
        <ShieldCheck :size="13" />
        API Key 保存于本地 SQLite,不会返回给前端页面;仅在你配置的模型服务调用时,才会发送简历、JD
        与回答等完成面试所必需的数据。
      </p>
    </section>

    <section class="card">
      <div class="card-head">
        <div class="head-icon"><Database :size="17" /></div>
        <div>
          <div class="section-title">面试默认配置</div>
          <p class="section-note">新建面试时会自动带入这些参数,创建时仍可调整。</p>
        </div>
      </div>

      <div class="field-grid three">
        <label class="field">
          <span>默认难度</span>
          <el-select v-model="defaults.difficulty">
            <el-option
              v-for="option in DIFFICULTY_OPTIONS"
              :key="option.value"
              :value="option.value"
              :label="option.label"
            />
          </el-select>
        </label>
        <label class="field">
          <span>默认风格</span>
          <el-select v-model="defaults.style">
            <el-option
              v-for="option in STYLE_OPTIONS"
              :key="option.value"
              :value="option.value"
              :label="option.label"
            />
          </el-select>
        </label>
        <label class="field">
          <span>默认题量</span>
          <el-input-number v-model="defaults.total_questions" :min="3" :max="30" style="width: 100%" />
        </label>
        <label class="field">
          <span>每题最大追问次数</span>
          <el-select v-model="defaults.follow_up_limit">
            <el-option :value="0" label="不追问" />
            <el-option :value="1" label="1 次" />
            <el-option :value="2" label="2 次" />
            <el-option :value="3" label="3 次" />
          </el-select>
        </label>
        <label class="field">
          <span>最大追问深度</span>
          <el-select v-model="defaults.max_follow_up_depth">
            <el-option :value="1" label="浅层" />
            <el-option :value="2" label="中等" />
            <el-option :value="3" label="深入" />
          </el-select>
        </label>
        <label class="field">
          <span>朗读语速</span>
          <el-select v-model="defaults.speech_rate">
            <el-option :value="0.8" label="0.8x" />
            <el-option :value="1" label="1.0x" />
            <el-option :value="1.2" label="1.2x" />
            <el-option :value="1.5" label="1.5x" />
          </el-select>
        </label>
      </div>

      <div class="toggle-row">
        <div class="toggle-item">
          <span>自动朗读面试官问题</span>
          <el-switch v-model="defaults.auto_speak" />
        </div>
        <div class="toggle-item">
          <span>默认语音模式</span>
          <el-radio-group v-model="defaults.voice_mode">
            <el-radio-button value="text">文本</el-radio-button>
            <el-radio-button value="voice">语音辅助</el-radio-button>
          </el-radio-group>
        </div>
      </div>

      <div class="form-actions">
        <el-button type="primary" :loading="savingDefaults" @click="saveDefaults">
          <Save :size="14" class="btn-icon" /> 保存默认配置
        </el-button>
      </div>
    </section>

    <section class="card">
      <div class="card-head">
        <div class="head-icon"><HardDrive :size="17" /></div>
        <div>
          <div class="section-title">数据管理</div>
          <p class="section-note">面试数据完全保存在本地,不依赖任何云端数据库。</p>
        </div>
      </div>

      <div v-if="statsLoading" class="stats-loading">
        <Loader2 :size="16" class="spin" /> 正在读取本地数据…
      </div>
      <template v-else-if="stats">
        <div class="stats-grid">
          <div class="stat">
            <span>面试会话</span>
            <b>{{ stats.interviews }}</b>
          </div>
          <div class="stat">
            <span>简历文件</span>
            <b>{{ stats.resumes }}</b>
          </div>
          <div class="stat">
            <span>对话消息</span>
            <b>{{ stats.messages }}</b>
          </div>
          <div class="stat">
            <span>数据库大小</span>
            <b>{{ formatBytes(stats.database_size) }}</b>
          </div>
          <div class="stat">
            <span>简历占用</span>
            <b>{{ formatBytes(stats.uploads_size) }}</b>
          </div>
        </div>
        <div class="data-path">
          <span>数据目录</span>
          <code>{{ stats.data_dir }}</code>
        </div>
      </template>

      <div class="form-actions danger-actions">
        <el-button @click="loadStats"><RefreshCw :size="14" class="btn-icon" /> 刷新统计</el-button>
        <el-button type="danger" plain @click="clearResumes">
          <Trash2 :size="14" class="btn-icon" /> 删除全部简历文件
        </el-button>
        <el-button type="danger" @click="clearInterviews">
          <Trash2 :size="14" class="btn-icon" /> 清除全部面试记录
        </el-button>
      </div>
      <p class="data-note">
        清除操作不可恢复。如需长期归档,请先在报告页导出 Markdown 或 HTML。
      </p>
    </section>

    <section class="card about">
      <div class="about-row">
        <strong>InterviewLab</strong>
        <span class="il-tag">v{{ store.health?.version ?? '0.1.0' }}</span>
        <span class="il-tag">本地运行</span>
        <span class="il-tag">无需登录</span>
      </div>
      <p>
        本地 AI 模拟面试工作台。前端 Vue 3 + TypeScript,后端 FastAPI + SQLite。所有面试记录、简历与报告均保存在本机
        data 目录中。
      </p>
      <p v-if="store.health" class="about-meta">
        服务状态:{{ store.health.status === 'ok' ? '正常' : store.health.status }} ·
        数据库:{{ store.health.db }} · 检测时间 {{ formatDateTime(new Date().toISOString()) }}
      </p>
    </section>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.settings-page {
  max-width: 940px;
}

.card {
  margin-bottom: 16px;
}

.card-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 18px;

  > div:nth-child(2) {
    flex: 1;
    min-width: 0;
  }
}

.head-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: 0 0 34px;
  border-radius: 8px;
  background: $il-brand-soft;
  color: $il-brand;
}

.field-grid {
  display: grid;
  gap: 16px;

  &.two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  &.three {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

.span-2 {
  grid-column: span 2;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;

  > span {
    font-size: 12.5px;
    font-weight: 500;
    color: $il-text-secondary;
  }

  em {
    margin-left: 6px;
    font-style: normal;
    font-weight: 600;
    color: $il-brand;
    font-variant-numeric: tabular-nums;
  }

  small {
    font-size: 11.5px;
    color: $il-text-muted;
  }
}

.temp-field {
  margin-top: 16px;

  :deep(.el-slider) {
    padding: 0 4px;
  }
}

.form-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 18px;
  flex-wrap: wrap;
}

.btn-icon {
  margin-right: 5px;
}

.btn-icon-wrap {
  margin-right: 5px;
  display: inline-flex;
}

.spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.key-state {
  margin-left: auto;
  font-size: 11.5px;
  color: $il-text-muted;
}

.test-alert {
  margin-top: 14px;
}

.security-note {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid $il-border;
  font-size: 11.5px;
  line-height: 1.7;
  color: $il-text-muted;

  svg {
    flex-shrink: 0;
    margin-top: 3px;
  }
}

.toggle-row {
  display: flex;
  gap: 32px;
  margin-top: 18px;
  flex-wrap: wrap;
}

.toggle-item {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 12.5px;
  color: $il-text-secondary;
}

.stats-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 18px 0;
  font-size: 12.5px;
  color: $il-text-muted;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
}

.stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  border: 1px solid $il-border;
  border-radius: 8px;
  background: $il-surface-alt;

  span {
    font-size: 11px;
    color: $il-text-muted;
  }

  b {
    font-size: 17px;
    font-weight: 650;
    color: $il-text;
    font-variant-numeric: tabular-nums;
  }
}

.data-path {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
  font-size: 11.5px;

  span {
    color: $il-text-muted;
    flex-shrink: 0;
  }

  code {
    padding: 5px 9px;
    border-radius: 6px;
    background: $il-surface-alt;
    border: 1px solid $il-border;
    font-family: $il-mono;
    font-size: 11.5px;
    color: $il-text-secondary;
    overflow-wrap: anywhere;
  }
}

.danger-actions {
  padding-top: 16px;
  border-top: 1px solid $il-border;
}

.data-note {
  margin-top: 10px;
  font-size: 11.5px;
  color: $il-text-muted;
}

.about-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;

  strong {
    font-size: 14px;
  }
}

.about p {
  font-size: 12.5px;
  line-height: 1.75;
  color: $il-text-secondary;
}

.about-meta {
  margin-top: 6px;
  color: $il-text-muted;
  font-size: 11.5px;
}

@media (max-width: 1100px) {
  .field-grid.three,
  .stats-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
