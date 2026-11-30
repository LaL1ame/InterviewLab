<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowLeft,
  Check,
  Clock,
  Loader2,
  Mic,
  Pause,
  Play,
  Send,
  SkipForward,
  Square,
  Volume2,
  VolumeX,
} from 'lucide-vue-next'
import { api, ApiError } from '@/api'
import StatusTag from '@/components/StatusTag.vue'
import { DIFFICULTY_LABELS, MODE_LABELS, STYLE_LABELS } from '@/constants'
import { useSettingsStore } from '@/stores/settings'
import type { Interview, Message, StreamHandlers } from '@/types'
import { formatClock, formatDateTime, parseDate } from '@/utils/format'
import { useSpeechRecognition, useSpeechSynthesis } from '@/composables/useSpeech'

const route = useRoute()
const router = useRouter()
const settingsStore = useSettingsStore()

const interviewId = Number(route.params.id)
const interview = ref<Interview | null>(null)
const messages = ref<Message[]>([])
const loading = ref(true)
const loadError = ref('')
const streaming = ref(false)
const streamText = ref('')
const phaseText = ref('')
const input = ref('')
const finishing = ref(false)
const mode = ref<'text' | 'voice'>('text')
const autoSpeak = ref(true)
const speechRate = ref(1)
const elapsed = ref(0)
const chatRef = ref<HTMLElement | null>(null)
const micError = ref('')
const lastStreamError = ref('')
const lastSpokenId = ref(0)
const initialized = ref(false)

let timerId: number | undefined

const {
  supported: micSupported,
  listening,
  error: recognitionError,
  start: startMic,
  stop: stopMic,
} = useSpeechRecognition()
const {
  supported: ttsSupported,
  speaking,
  speak,
  cancel: cancelSpeech,
} = useSpeechSynthesis()

const currentQuestion = computed(() => {
  const data = interview.value
  if (!data) return null
  return data.questions.find((question) => question.id === data.current_question_id) ?? null
})

const answeredCount = computed(
  () =>
    interview.value?.questions.filter((question) =>
      ['answered', 'skipped'].includes(question.status),
    ).length ?? 0,
)

const totalQuestions = computed(() => interview.value?.questions.length ?? 0)

const progressPercent = computed(() => {
  if (!totalQuestions.value) return 0
  return Math.round((answeredCount.value / totalQuestions.value) * 100)
})

const isPaused = computed(() => interview.value?.status === 'PAUSED')
const isCompleted = computed(() => interview.value?.status === 'COMPLETED')
const isFailed = computed(() => interview.value?.status === 'FAILED')

const canAnswer = computed(
  () =>
    interview.value?.status === 'IN_PROGRESS' &&
    Boolean(currentQuestion.value) &&
    !streaming.value,
)

const statusText = computed(() => {
  if (!interview.value) return ''
  if (streaming.value) return phaseText.value || '面试官正在输入…'
  switch (interview.value.status) {
    case 'IN_PROGRESS':
      return '面试进行中'
    case 'PAUSED':
      return '面试已暂停'
    case 'COMPLETED':
      return '面试已结束'
    case 'FAILED':
      return '报告生成失败,可重试'
    default:
      return '等待开始'
  }
})

const questionDifficulty = computed(() =>
  currentQuestion.value
    ? (DIFFICULTY_LABELS[currentQuestion.value.difficulty] ?? currentQuestion.value.difficulty)
    : '',
)

const placeholder = computed(() => {
  if (isPaused.value) return '面试已暂停,恢复后可继续作答。'
  if (isCompleted.value) return '面试已结束,可以生成或查看报告。'
  if (isFailed.value) return '面试已结束,请重新生成报告。'
  return '输入你的回答 · Enter 发送,Shift + Enter 换行'
})

function apply(data: Interview): void {
  interview.value = data
  messages.value = [...data.messages]
  if (!initialized.value) {
    const ids = data.messages
      .filter((message) => message.role === 'interviewer')
      .map((message) => message.id)
    lastSpokenId.value = ids.length ? Math.max(...ids) : 0
    initialized.value = true
  }
  syncTimer()
  void scrollToBottom()
}

function syncTimer(): void {
  stopTimer()
  const data = interview.value
  if (!data) return
  const start = parseDate(data.started_at)?.getTime()
  if (!start) return
  const end = data.completed_at ? (parseDate(data.completed_at)?.getTime() ?? Date.now()) : Date.now()
  elapsed.value = Math.max(0, (end - start) / 1000)
  if (data.status === 'IN_PROGRESS') {
    timerId = window.setInterval(() => {
      elapsed.value += 1
    }, 1000)
  }
}

function stopTimer(): void {
  if (timerId !== undefined) {
    window.clearInterval(timerId)
    timerId = undefined
  }
}

async function loadInterview(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    const data = await api.getInterview(interviewId)
    apply(data)
    if (data.status === 'CREATED') {
      await startInterview()
    }
  } catch (err) {
    loadError.value = err instanceof ApiError ? err.message : '加载面试失败'
  } finally {
    loading.value = false
  }
}

async function refresh(): Promise<void> {
  try {
    const data = await api.getInterview(interviewId)
    apply(data)
  } catch (err) {
    if (err instanceof ApiError) ElMessage.error(err.message)
  }
}

async function scrollToBottom(): Promise<void> {
  await nextTick()
  const element = chatRef.value
  if (element) element.scrollTop = element.scrollHeight
}

function handlers(): StreamHandlers {
  return {
    onStatus(data) {
      phaseText.value = data.text
    },
    onDelta(data) {
      streamText.value += data.text
      void scrollToBottom()
    },
    onQuestion(data) {
      const data_ = interview.value
      if (!data_) return
      const question = data_.questions.find((item) => item.id === data.id)
      if (question) {
        question.follow_up_count = data.follow_up_count
        question.status = 'active'
      }
      data_.current_question_id = data.id
      phaseText.value = ''
    },
    onError(data) {
      lastStreamError.value = data.message
      ElMessage.error(data.message)
    },
  }
}

async function startInterview(): Promise<void> {
  if (streaming.value) return
  streaming.value = true
  streamText.value = ''
  phaseText.value = '正在准备开场问题…'
  lastStreamError.value = ''
  try {
    await api.startInterview(interviewId, handlers())
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '开始面试失败')
  } finally {
    streaming.value = false
    await refresh()
    streamText.value = ''
    phaseText.value = ''
    speakLatest()
  }
}

async function sendAnswer(): Promise<void> {
  const text = input.value.trim()
  const question = currentQuestion.value
  if (!text || !question || !canAnswer.value) return
  cancelSpeech()
  if (listening.value) stopMic()
  lastStreamError.value = ''
  streaming.value = true
  streamText.value = ''
  phaseText.value = '面试官正在分析你的回答…'
  messages.value.push({
    id: -Date.now(),
    question_id: question.id,
    role: 'candidate',
    content: text,
    message_type: 'answer',
    created_at: new Date().toISOString(),
  })
  input.value = ''
  void scrollToBottom()
  try {
    await api.answer(interviewId, text, handlers())
  } catch (err) {
    const message = err instanceof ApiError ? err.message : '提交回答失败'
    ElMessage.error(message)
  } finally {
    streaming.value = false
    await refresh()
    streamText.value = ''
    phaseText.value = ''
    speakLatest()
  }
}

function speakLatest(): void {
  const interviewerMessages = messages.value.filter(
    (message) =>
      message.role === 'interviewer' && ['question', 'follow_up'].includes(message.message_type),
  )
  const latest = interviewerMessages[interviewerMessages.length - 1]
  if (!latest || latest.id <= lastSpokenId.value) return
  lastSpokenId.value = latest.id
  if (autoSpeak.value && ttsSupported) {
    speak(latest.content, speechRate.value)
  }
}

function toggleMic(): void {
  if (listening.value) {
    stopMic()
    return
  }
  startMic(input.value, (text) => {
    input.value = text
  })
}

function onKeydown(event: Event): void {
  const keyboard = event as KeyboardEvent
  if (keyboard.key === 'Enter' && !keyboard.shiftKey && !keyboard.isComposing) {
    keyboard.preventDefault()
    void sendAnswer()
  }
}

async function togglePause(): Promise<void> {
  if (!interview.value || streaming.value) return
  try {
    if (isPaused.value) {
      await api.resumeInterview(interviewId)
      ElMessage.success('面试已恢复')
    } else {
      await api.pauseInterview(interviewId)
      ElMessage.success('面试已暂停,当前进度已保存')
      cancelSpeech()
      if (listening.value) stopMic()
    }
    await refresh()
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '操作失败')
  }
}

async function skipQuestion(): Promise<void> {
  if (!canAnswer.value) return
  try {
    await ElMessageBox.confirm(
      '跳过当前问题后不会记录本题回答,面试会继续下一题。',
      '跳过本题',
      { type: 'warning', confirmButtonText: '跳过' },
    )
  } catch {
    return
  }
  try {
    const result = await api.skipQuestion(interviewId)
    apply(result.interview)
    if (!result.completed) speakLatest()
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '跳过失败')
  }
}

async function finishInterview(): Promise<void> {
  if (!interview.value || finishing.value) return
  if (interview.value.has_report) {
    void router.push(`/interviews/${interviewId}/report`)
    return
  }
  const done = ['COMPLETED', 'FAILED'].includes(interview.value.status)
  try {
    await ElMessageBox.confirm(
      done
        ? '将根据完整对话重新生成面试报告。'
        : '结束面试后不能继续作答,并会立即根据完整对话生成报告。',
      done ? '生成面试报告' : '结束面试',
      {
        type: 'warning',
        confirmButtonText: done ? '生成报告' : '结束并生成报告',
        cancelButtonText: '继续面试',
      },
    )
  } catch {
    return
  }
  finishing.value = true
  try {
    await api.finishInterview(interviewId)
    ElMessage.success('面试报告已生成')
    await router.push(`/interviews/${interviewId}/report`)
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '报告生成失败')
    await refresh()
  } finally {
    finishing.value = false
  }
}

function openReport(): void {
  void router.push(`/interviews/${interviewId}/report`)
}

async function resumeFromBanner(): Promise<void> {
  await togglePause()
}

onMounted(async () => {
  await settingsStore.load()
  const defaults = settingsStore.settings?.interview
  if (defaults) {
    mode.value = defaults.voice_mode
    autoSpeak.value = defaults.auto_speak
    speechRate.value = defaults.speech_rate
  }
  await loadInterview()
})

onBeforeUnmount(() => {
  stopTimer()
  cancelSpeech()
  if (listening.value) stopMic()
})
</script>

<template>
  <div class="interview-page">
    <div v-if="loading" class="loading-state">
      <Loader2 :size="22" class="spin" />
      <span>正在加载面试…</span>
    </div>

    <div v-else-if="loadError" class="loading-state error">
      <el-alert type="error" :title="loadError" :closable="false" show-icon />
      <el-button @click="router.push('/dashboard')">返回工作台</el-button>
    </div>

    <template v-else-if="interview">
      <header class="topbar">
        <div class="topbar-left">
          <router-link to="/dashboard" class="back-link">
            <ArrowLeft :size="15" /> 工作台
          </router-link>
          <div class="title-row">
            <h1>{{ interview.job_title }}</h1>
            <StatusTag :status="interview.status" />
          </div>
          <div class="meta-row">
            <span>{{ MODE_LABELS[interview.interview_mode] ?? interview.interview_mode }}</span>
            <i></i>
            <span>{{ DIFFICULTY_LABELS[interview.difficulty] ?? interview.difficulty }}</span>
            <i></i>
            <span>{{ STYLE_LABELS[interview.style] ?? interview.style }}</span>
            <i></i>
            <span>{{ interview.questions.length }} 题</span>
            <template v-if="interview.company">
              <i></i><span>{{ interview.company }}</span>
            </template>
          </div>
        </div>
        <div class="topbar-right">
          <div class="timer">
            <Clock :size="15" />
            <span class="mono">{{ formatClock(elapsed) }}</span>
          </div>
          <el-button
            v-if="['IN_PROGRESS', 'PAUSED'].includes(interview.status)"
            :disabled="streaming"
            @click="togglePause"
          >
            <component :is="isPaused ? Play : Pause" :size="15" class="btn-icon" />
            {{ isPaused ? '恢复面试' : '暂停面试' }}
          </el-button>
          <el-button
            :type="interview.has_report ? 'primary' : 'danger'"
            :plain="!interview.has_report"
            :loading="finishing"
            @click="finishInterview"
          >
            {{ interview.has_report ? '查看报告' : isCompleted || isFailed ? '生成报告' : '结束面试' }}
          </el-button>
        </div>
      </header>

      <div class="banner-stack">
        <el-alert v-if="isPaused" type="warning" :closable="false" show-icon>
          <template #title>
            面试已暂停,当前题目与进度已保存。
            <el-button link type="primary" class="banner-action" @click="resumeFromBanner">
              恢复面试
            </el-button>
          </template>
        </el-alert>
        <el-alert v-if="isCompleted" type="success" :closable="false" show-icon>
          <template #title>
            面试已结束,可以查看本次面试报告。
            <el-button link type="primary" class="banner-action" @click="openReport">
              查看报告
            </el-button>
          </template>
        </el-alert>
        <el-alert v-if="isFailed" type="error" :closable="false" show-icon>
          <template #title>
            报告生成失败:{{ interview.fail_reason || '模型服务异常' }}
            <el-button link type="primary" class="banner-action" @click="finishInterview">
              重新生成报告
            </el-button>
          </template>
        </el-alert>
      </div>

      <div class="workspace">
        <aside class="panel side-panel left-panel">
          <div class="panel-section">
            <div class="panel-label">面试信息</div>
            <dl class="info-list">
              <div><dt>候选人</dt><dd>{{ interview.candidate_name || '未填写' }}</dd></div>
              <div><dt>开始时间</dt><dd>{{ formatDateTime(interview.started_at) }}</dd></div>
              <div><dt>简历</dt><dd>{{ interview.resume_file_name || '未使用' }}</dd></div>
              <div>
                <dt>考察范围</dt>
                <dd>{{ interview.scope.length ? interview.scope.join('、') : '按岗位覆盖' }}</dd>
              </div>
            </dl>
          </div>

          <div class="panel-section">
            <div class="panel-label">进度 {{ answeredCount }} / {{ totalQuestions }}</div>
            <el-progress :percentage="progressPercent" :show-text="false" :stroke-width="6" />
          </div>

          <div class="panel-section grow">
            <div class="panel-label">题目列表</div>
            <div class="question-list">
              <div
                v-for="question in interview.questions"
                :key="question.id"
                class="question-item"
                :class="{
                  active: question.id === interview.current_question_id,
                  done: question.status === 'answered',
                  skipped: question.status === 'skipped',
                }"
              >
                <span class="q-index">
                  <Check v-if="question.status === 'answered'" :size="12" />
                  <template v-else-if="question.status === 'skipped'">—</template>
                  <template v-else>{{ question.sequence }}</template>
                </span>
                <span class="q-body">
                  <b>{{ question.topic || '综合问题' }}</b>
                  <small>{{ question.dimension }}</small>
                </span>
              </div>
            </div>
          </div>
        </aside>

        <section class="panel chat-panel">
          <div class="chat-head">
            <span class="chat-title">面试对话</span>
            <span class="chat-status" :class="{ busy: streaming }">
              <i></i>{{ statusText }}
            </span>
          </div>

          <div ref="chatRef" class="messages">
            <template v-for="message in messages" :key="message.id">
              <div v-if="message.message_type === 'transition'" class="transition-line">
                {{ message.content }}
              </div>
              <div v-else class="bubble-row" :class="message.role">
                <div v-if="message.role === 'interviewer'" class="avatar">AI</div>
                <div class="bubble">
                  <div class="bubble-meta">
                    <span>{{ message.role === 'interviewer' ? '面试官' : '你' }}</span>
                    <span v-if="message.message_type === 'follow_up'" class="il-tag is-brand">追问</span>
                  </div>
                  <p>{{ message.content }}</p>
                </div>
              </div>
            </template>

            <div v-if="streaming" class="bubble-row interviewer">
              <div class="avatar">AI</div>
              <div class="bubble streaming">
                <div class="bubble-meta"><span>面试官</span></div>
                <p v-if="streamText">{{ streamText }}<span class="caret"></span></p>
                <p v-else class="thinking">
                  <Loader2 :size="14" class="spin" />{{ phaseText || '正在输入…' }}
                </p>
              </div>
            </div>

            <div v-if="!messages.length && !streaming" class="chat-empty">
              <strong>面试即将开始</strong>
              <p>面试官会根据你的简历与岗位生成第一道问题。</p>
            </div>
          </div>

          <div class="composer">
            <div v-if="micError || recognitionError" class="composer-note error">
              {{ micError || recognitionError }}
            </div>
            <div v-else-if="listening" class="composer-note">
              正在聆听,识别结果会实时填入输入框,确认后再发送。
            </div>
            <el-input
              v-model="input"
              type="textarea"
              resize="none"
              :autosize="{ minRows: 2, maxRows: 6 }"
              :placeholder="placeholder"
              :disabled="!canAnswer"
              @keydown="onKeydown"
            />
            <div class="composer-foot">
              <div class="voice-tools">
                <el-tooltip :content="micSupported ? '语音输入(中文)' : '当前浏览器不支持语音识别'" placement="top">
                  <el-button
                    circle
                    size="small"
                    :type="listening ? 'danger' : 'default'"
                    :disabled="!canAnswer || !micSupported"
                    @click="toggleMic"
                  >
                    <component :is="listening ? Square : Mic" :size="14" />
                  </el-button>
                </el-tooltip>
                <el-select v-model="mode" size="small" style="width: 104px">
                  <el-option value="text" label="文本模式" />
                  <el-option value="voice" label="语音辅助" />
                </el-select>
                <el-switch
                  v-model="autoSpeak"
                  size="small"
                  :disabled="!ttsSupported"
                  active-text="朗读题目"
                />
                <el-button v-if="speaking" link size="small" @click="cancelSpeech">
                  <VolumeX :size="14" /> 停止朗读
                </el-button>
                <span v-else-if="!ttsSupported" class="unsupported">浏览器不支持朗读</span>
              </div>
              <div class="send-tools">
                <el-button link :disabled="!canAnswer" @click="skipQuestion">
                  <SkipForward :size="14" /> 跳过本题
                </el-button>
                <el-button
                  type="primary"
                  :disabled="!canAnswer || !input.trim()"
                  :loading="streaming"
                  @click="sendAnswer"
                >
                  <Send :size="14" class="btn-icon" /> 发送
                </el-button>
              </div>
            </div>
          </div>
        </section>

        <aside class="panel side-panel right-panel">
          <div class="panel-section">
            <div class="panel-label">当前题目</div>
            <template v-if="currentQuestion">
              <div class="q-tags">
                <span class="il-tag is-brand">
                  第 {{ currentQuestion.sequence }} / {{ totalQuestions }} 题
                </span>
                <span class="il-tag">{{ currentQuestion.dimension }}</span>
                <span class="il-tag">{{ questionDifficulty }}</span>
              </div>
              <p class="q-text">{{ currentQuestion.question }}</p>
              <p v-if="currentQuestion.objective" class="q-objective">
                考察目标:{{ currentQuestion.objective }}
              </p>
              <p v-if="currentQuestion.follow_up_count" class="q-follow">
                本题已追问 {{ currentQuestion.follow_up_count }} 次
              </p>
            </template>
            <p v-else class="muted small">暂无进行中的题目。</p>
          </div>

          <div class="panel-section">
            <div class="panel-label">面试计划</div>
            <p class="plan-summary">{{ interview.plan_summary || '—' }}</p>
          </div>

          <div class="panel-section">
            <div class="panel-label">语音</div>
            <div class="voice-row">
              <span>朗读语速</span>
              <el-select v-model="speechRate" size="small" style="width: 92px" @change="cancelSpeech">
                <el-option :value="0.8" label="0.8x" />
                <el-option :value="1" label="1.0x" />
                <el-option :value="1.2" label="1.2x" />
                <el-option :value="1.5" label="1.5x" />
              </el-select>
            </div>
            <el-button
              size="small"
              :disabled="!ttsSupported || streaming || !messages.length"
              @click="speak(currentQuestion?.question || '', speechRate)"
            >
              <Volume2 :size="14" /> 朗读当前题目
            </el-button>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.interview-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
  padding: 16px 22px;
  gap: 12px;
  overflow: hidden;
}

.loading-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: $il-text-muted;
  font-size: 13px;

  &.error {
    gap: 16px;
  }
}

.spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.topbar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  flex-shrink: 0;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 6px;
  font-size: 12px;
  color: $il-text-muted;

  &:hover {
    color: $il-brand;
  }
}

.title-row {
  display: flex;
  align-items: center;
  gap: 10px;

  h1 {
    font-size: 20px;
    font-weight: 650;
    letter-spacing: -0.2px;
  }
}

.meta-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 5px;
  font-size: 12px;
  color: $il-text-muted;

  i {
    width: 3px;
    height: 3px;
    border-radius: 50%;
    background: #c9ced6;
  }
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-top: 14px;
}

.timer {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 11px;
  border: 1px solid $il-border;
  border-radius: 7px;
  background: $il-surface;
  color: $il-text-secondary;
  font-size: 12.5px;

  .mono {
    font-variant-numeric: tabular-nums;
  }
}

.btn-icon {
  margin-right: 5px;
}

.banner-stack {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex-shrink: 0;

  &:empty {
    display: none;
  }
}

.banner-action {
  margin-left: 8px;
  font-size: 12px;
}

.workspace {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 228px minmax(0, 1fr) 284px;
  gap: 14px;
}

.panel {
  @include il-card;
  min-height: 0;
}

.side-panel {
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  padding: 16px;
  gap: 18px;
}

.panel-section {
  display: flex;
  flex-direction: column;
  gap: 9px;

  &.grow {
    min-height: 0;
  }
}

.panel-label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.7px;
  text-transform: uppercase;
  color: $il-text-muted;
}

.info-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
  font-size: 12.5px;

  > div {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  dt {
    color: $il-text-muted;
    font-size: 11px;
  }

  dd {
    margin: 0;
    color: $il-text;
    overflow-wrap: anywhere;
    line-height: 1.55;
  }
}

.question-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 0 -6px;
}

.question-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 7px 6px;
  border-radius: 7px;
  color: $il-text-secondary;

  &.active {
    background: $il-brand-soft;

    .q-index {
      border-color: $il-brand;
      color: $il-brand;
    }

    .q-body b {
      color: $il-brand;
    }
  }

  &.done .q-index {
    background: $il-success-soft;
    border-color: #cfe8d8;
    color: $il-success;
  }

  &.skipped .q-index {
    color: $il-text-muted;
  }
}

.q-index {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  flex: 0 0 20px;
  border: 1px solid $il-border;
  border-radius: 50%;
  font-size: 10.5px;
  color: $il-text-muted;
  margin-top: 1px;
}

.q-body {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 1px;

  b {
    font-size: 12px;
    font-weight: 500;
    color: $il-text-secondary;
    @include il-ellipsis;
  }

  small {
    font-size: 10.5px;
    color: $il-text-muted;
  }
}

.chat-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.chat-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 18px;
  border-bottom: 1px solid $il-border;
  flex-shrink: 0;
}

.chat-title {
  font-size: 13.5px;
  font-weight: 600;
}

.chat-status {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: $il-text-muted;

  i {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #9aa1ab;
  }

  &.busy {
    color: $il-brand;

    i {
      background: $il-brand;
      animation: pulse 1.2s ease-in-out infinite;
    }
  }
}

@keyframes pulse {
  50% {
    opacity: 0.35;
  }
}

.messages {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.bubble-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  max-width: 100%;

  &.candidate {
    justify-content: flex-end;

    .bubble {
      background: $il-brand-soft;
      border-color: #dbe3f4;
      max-width: 76%;

      .bubble-meta span {
        color: $il-brand;
      }
    }
  }
}

.avatar {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  border-radius: 7px;
  background: $il-brand;
  color: #fff;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.2px;
  margin-top: 2px;
}

.bubble {
  max-width: 78%;
  padding: 9px 13px;
  border: 1px solid $il-border;
  border-radius: 10px;
  background: $il-surface-alt;

  p {
    font-size: 13.5px;
    line-height: 1.75;
    color: $il-text;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  &.streaming {
    border-color: #dbe3f4;
    background: #fbfcff;
  }
}

.bubble-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 3px;

  span:first-child {
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.4px;
    color: $il-text-muted;
  }
}

.caret {
  display: inline-block;
  width: 2px;
  height: 15px;
  margin-left: 2px;
  vertical-align: -2px;
  background: $il-brand;
  animation: blink 1s steps(2) infinite;
}

@keyframes blink {
  50% {
    opacity: 0;
  }
}

.thinking {
  display: flex;
  align-items: center;
  gap: 6px;
  color: $il-text-muted;
  font-size: 12.5px;
}

.transition-line {
  align-self: center;
  font-size: 11.5px;
  color: $il-text-muted;
  padding: 2px 10px;
  background: $il-surface-alt;
  border-radius: 20px;
}

.chat-empty {
  margin: auto;
  text-align: center;
  color: $il-text-muted;

  strong {
    display: block;
    font-size: 14px;
    color: $il-text-secondary;
    margin-bottom: 4px;
  }

  p {
    font-size: 12.5px;
  }
}

.composer {
  border-top: 1px solid $il-border;
  padding: 12px 16px 12px;
  background: $il-surface;
  flex-shrink: 0;
}

.composer-note {
  margin-bottom: 8px;
  font-size: 11.5px;
  color: $il-brand;

  &.error {
    color: $il-danger;
  }
}

.composer-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 10px;
}

.voice-tools {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

:deep(.el-switch__label) {
  font-size: 12px;
  color: $il-text-muted;
}

.unsupported {
  font-size: 11px;
  color: $il-text-muted;
}

.send-tools {
  display: flex;
  align-items: center;
  gap: 8px;
}

.q-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.q-text {
  font-size: 13px;
  line-height: 1.7;
  color: $il-text;
}

.q-objective,
.q-follow {
  font-size: 11.5px;
  line-height: 1.6;
  color: $il-text-muted;
}

.q-follow {
  color: $il-warning;
}

.plan-summary {
  font-size: 12px;
  line-height: 1.7;
  color: $il-text-secondary;
}

.voice-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: $il-text-secondary;
}

.muted {
  color: $il-text-muted;
}

.small {
  font-size: 12px;
}

@media (max-width: 1360px) {
  .workspace {
    grid-template-columns: 208px minmax(0, 1fr) 260px;
  }
}
</style>
