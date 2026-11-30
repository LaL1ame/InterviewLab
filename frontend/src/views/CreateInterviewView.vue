<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, FileText, Loader2, Paperclip, UploadCloud, X } from 'lucide-vue-next'
import { api, ApiError } from '@/api'
import PageHeader from '@/components/PageHeader.vue'
import {
  DIFFICULTY_LABELS,
  DIFFICULTY_OPTIONS,
  MODE_LABELS,
  MODE_OPTIONS,
  SCOPE_OPTIONS,
  STYLE_LABELS,
  STYLE_OPTIONS,
  getPreset,
} from '@/constants'
import { useSettingsStore } from '@/stores/settings'
import type { InterviewCreatePayload, Resume } from '@/types'
import { formatBytes } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const settingsStore = useSettingsStore()

const QUESTION_PRESETS = [5, 10, 15, 20]
const MAX_FILE = 10 * 1024 * 1024

const form = reactive({
  candidate_name: '',
  job_title: '',
  company: '',
  interview_mode: 'comprehensive',
  difficulty: 'mid',
  style: 'standard',
  total_questions: 8,
  customQuestions: false,
  customCount: 8,
  duration: 0,
  jd: '',
  custom_scope: '',
  scope: [] as string[],
})

const followUpLimit = ref(2)
const followUpDepth = ref(2)
const resumes = ref<Resume[]>([])
const selectedResumeId = ref<number | null>(null)
const selectedResume = computed(
  () => resumes.value.find((item) => item.id === selectedResumeId.value) ?? null,
)
const resumeInput = ref<HTMLInputElement | null>(null)
const uploading = ref(false)
const uploadError = ref('')
const loadingResumes = ref(false)
const previewOpen = ref(false)
const previewResume = ref<Resume | null>(null)
const previewLoading = ref(false)
const submitting = ref(false)
const formError = ref('')

const preset = getPreset(route.query.preset)
const questionCount = computed(() =>
  form.customQuestions ? form.customCount : form.total_questions,
)

const summaryScope = computed(() => {
  const items = [...form.scope]
  if (form.custom_scope.trim()) items.push(form.custom_scope.trim())
  return items
})

async function bootstrap(): Promise<void> {
  await settingsStore.load()
  const defaults = settingsStore.settings?.interview
  if (defaults) {
    form.difficulty = defaults.difficulty
    form.style = defaults.style
    if (QUESTION_PRESETS.includes(defaults.total_questions)) {
      form.total_questions = defaults.total_questions
    } else {
      form.customQuestions = true
      form.customCount = Math.min(30, Math.max(3, defaults.total_questions))
    }
    followUpLimit.value = defaults.follow_up_limit
    followUpDepth.value = defaults.max_follow_up_depth
  }
  if (preset) {
    if (preset.jobTitle) form.job_title = preset.jobTitle
    form.interview_mode = preset.mode
    form.scope = [...preset.scope]
    if (QUESTION_PRESETS.includes(preset.questions)) {
      form.total_questions = preset.questions
      form.customQuestions = false
    } else {
      form.customQuestions = true
      form.customCount = preset.questions
    }
  }
  await loadResumes()
}

async function loadResumes(): Promise<void> {
  loadingResumes.value = true
  try {
    resumes.value = await api.listResumes()
    if (!selectedResumeId.value && resumes.value.length === 1) {
      selectedResumeId.value = resumes.value[0].id
    }
  } catch (err) {
    uploadError.value = err instanceof ApiError ? err.message : '加载简历列表失败'
  } finally {
    loadingResumes.value = false
  }
}

onMounted(bootstrap)

function pickFile(): void {
  resumeInput.value?.click()
}

async function onFilePicked(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  uploadError.value = ''
  const suffix = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
  if (!['.pdf', '.txt', '.md', '.markdown'].includes(suffix)) {
    uploadError.value = '仅支持 PDF、TXT、Markdown 格式。'
    return
  }
  if (file.size > MAX_FILE) {
    uploadError.value = '文件不能超过 10 MiB。'
    return
  }
  uploading.value = true
  try {
    const resume = await api.uploadResume(file)
    resumes.value = [resume, ...resumes.value.filter((item) => item.id !== resume.id)]
    selectedResumeId.value = resume.id
    ElMessage.success(`简历已解析,共 ${resume.char_count} 字`)
  } catch (err) {
    uploadError.value = err instanceof ApiError ? err.message : '上传失败'
  } finally {
    uploading.value = false
  }
}

function toggleScope(value: string): void {
  const index = form.scope.indexOf(value)
  if (index >= 0) form.scope.splice(index, 1)
  else if (form.scope.length < 20) form.scope.push(value)
}

function addCustomScope(): void {
  const value = form.custom_scope.trim()
  if (!value) return
  if (!form.scope.includes(value) && form.scope.length < 20) form.scope.push(value)
  form.custom_scope = ''
}

async function openPreview(): Promise<void> {
  if (!selectedResume.value) return
  previewOpen.value = true
  previewResume.value = null
  previewLoading.value = true
  try {
    previewResume.value = await api.getResume(selectedResume.value.id)
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '加载解析内容失败')
    previewOpen.value = false
  } finally {
    previewLoading.value = false
  }
}

async function deleteResumeFile(): Promise<void> {
  if (!selectedResume.value) return
  try {
    await ElMessageBox.confirm(
      '删除后,使用该简历的历史面试仍会保留,但简历文件与解析文本会被移除。',
      '删除简历文件',
      { type: 'warning', confirmButtonText: '删除' },
    )
  } catch {
    return
  }
  try {
    const resumeId = selectedResume.value.id
    await api.deleteResume(resumeId)
    resumes.value = resumes.value.filter((item) => item.id !== resumeId)
    selectedResumeId.value = null
    ElMessage.success('简历已删除')
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '删除失败')
  }
}

async function submit(): Promise<void> {
  formError.value = ''
  if (!form.job_title.trim()) {
    ElMessage.warning('请填写目标岗位')
    return
  }
  if (form.customQuestions && (form.customCount < 3 || form.customCount > 30)) {
    ElMessage.warning('自定义题量需在 3 到 30 之间')
    return
  }
  if (!settingsStore.llmReady) {
    formError.value = '尚未配置 LLM 服务,无法生成面试计划。请先前往「设置」完成模型配置。'
    return
  }
  const payload: InterviewCreatePayload = {
    candidate_name: form.candidate_name.trim() || null,
    job_title: form.job_title.trim(),
    company: form.company.trim() || null,
    interview_mode: form.interview_mode,
    difficulty: form.difficulty,
    style: form.style,
    total_questions: questionCount.value,
    duration_minutes: form.duration || null,
    resume_id: selectedResume.value?.id ?? null,
    jd: form.jd.trim() || null,
    scope: summaryScope.value,
    custom_scope: form.custom_scope.trim() || null,
    follow_up_limit: followUpLimit.value,
    max_follow_up_depth: followUpDepth.value,
  }
  submitting.value = true
  try {
    const interview = await api.createInterview(payload)
    ElMessage.success('面试计划已生成')
    await router.push(`/interviews/${interview.id}`)
  } catch (err) {
    formError.value =
      err instanceof ApiError ? err.message : '创建面试失败,请稍后重试。'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="page">
    <PageHeader
      eyebrow="New Interview"
      title="创建面试"
      description="告诉面试官你的目标岗位与背景,系统会据此生成一份个性化的面试计划。"
    >
      <template #actions>
        <el-button @click="router.push('/dashboard')">
          <ArrowLeft :size="15" class="btn-icon" /> 返回工作台
        </el-button>
      </template>
    </PageHeader>

    <el-alert
      v-if="formError"
      type="error"
      :title="formError"
      :closable="false"
      show-icon
      class="form-alert"
    />

    <el-alert
      v-if="!settingsStore.llmReady"
      type="warning"
      :closable="false"
      show-icon
      class="form-alert"
    >
      <template #title>
        尚未配置 LLM 服务,创建面试前请先到
        <router-link to="/settings" class="alert-link">设置</router-link>
        填写 Base URL、API Key 与模型名称。
      </template>
    </el-alert>

    <div class="create-grid">
      <div class="form-column">
        <section class="card">
          <div class="section-title">基本信息</div>
          <p class="section-note">岗位为必填,其余信息用于让问题更有针对性。</p>
          <div class="field-grid three">
            <label class="field">
              <span>候选人姓名<em>可选</em></span>
              <el-input v-model="form.candidate_name" maxlength="80" placeholder="你的姓名" />
            </label>
            <label class="field">
              <span>目标岗位<em>必填</em></span>
              <el-input v-model="form.job_title" maxlength="120" placeholder="例如:Python 后端工程师" />
            </label>
            <label class="field">
              <span>目标公司<em>可选</em></span>
              <el-input v-model="form.company" maxlength="120" placeholder="例如:字节跳动" />
            </label>
          </div>
        </section>

        <section class="card">
          <div class="section-title">面试配置</div>
          <p class="section-note">模式决定问题结构,难度与风格影响追问的深度和语气。</p>

          <div class="field">
            <span class="field-label">面试模式</span>
            <div class="mode-grid">
              <button
                v-for="option in MODE_OPTIONS"
                :key="option.value"
                type="button"
                class="option-card"
                :class="{ active: form.interview_mode === option.value }"
                @click="form.interview_mode = option.value"
              >
                <b>{{ option.label }}</b>
                <small>{{ option.hint }}</small>
              </button>
            </div>
          </div>

          <div class="field-grid two">
            <div class="field">
              <span class="field-label">面试难度</span>
              <div class="segmented">
                <button
                  v-for="option in DIFFICULTY_OPTIONS"
                  :key="option.value"
                  type="button"
                  :class="{ active: form.difficulty === option.value }"
                  @click="form.difficulty = option.value"
                >
                  {{ option.label }}
                </button>
              </div>
              <small class="hint">
                {{ DIFFICULTY_OPTIONS.find((item) => item.value === form.difficulty)?.hint }}
              </small>
            </div>
            <div class="field">
              <span class="field-label">面试风格</span>
              <div class="segmented">
                <button
                  v-for="option in STYLE_OPTIONS"
                  :key="option.value"
                  type="button"
                  :class="{ active: form.style === option.value }"
                  @click="form.style = option.value"
                >
                  {{ option.label }}
                </button>
              </div>
              <small class="hint">
                {{ STYLE_OPTIONS.find((item) => item.value === form.style)?.hint }}
              </small>
            </div>
          </div>

          <div class="field-grid two">
            <div class="field">
              <span class="field-label">面试题数量</span>
              <div class="segmented">
                <button
                  v-for="count in QUESTION_PRESETS"
                  :key="count"
                  type="button"
                  :class="{ active: !form.customQuestions && form.total_questions === count }"
                  @click="form.customQuestions = false; form.total_questions = count"
                >
                  {{ count }}
                </button>
                <button
                  type="button"
                  :class="{ active: form.customQuestions }"
                  @click="form.customQuestions = true"
                >
                  自定义
                </button>
              </div>
              <div v-if="form.customQuestions" class="custom-count">
                <el-input-number v-model="form.customCount" :min="3" :max="30" size="small" />
                <span class="muted">题</span>
              </div>
            </div>
            <div class="field">
              <span class="field-label">面试时长<em>可选</em></span>
              <el-select v-model="form.duration" style="width: 100%">
                <el-option :value="0" label="不限时长" />
                <el-option :value="30" label="约 30 分钟" />
                <el-option :value="45" label="约 45 分钟" />
                <el-option :value="60" label="约 60 分钟" />
                <el-option :value="90" label="约 90 分钟" />
              </el-select>
            </div>
          </div>

          <el-collapse class="advanced">
            <el-collapse-item name="advanced" title="高级设置">
              <div class="field-grid two">
                <div class="field">
                  <span class="field-label">每题最大追问次数</span>
                  <el-radio-group v-model="followUpLimit">
                    <el-radio-button :value="0">不追问</el-radio-button>
                    <el-radio-button :value="1">1 次</el-radio-button>
                    <el-radio-button :value="2">2 次</el-radio-button>
                    <el-radio-button :value="3">3 次</el-radio-button>
                  </el-radio-group>
                </div>
                <div class="field">
                  <span class="field-label">最大追问深度</span>
                  <el-radio-group v-model="followUpDepth">
                    <el-radio-button :value="1">浅层</el-radio-button>
                    <el-radio-button :value="2">中等</el-radio-button>
                    <el-radio-button :value="3">深入</el-radio-button>
                  </el-radio-group>
                </div>
              </div>
            </el-collapse-item>
          </el-collapse>
        </section>

        <section class="card">
          <div class="section-title">简历</div>
          <p class="section-note">
            支持 PDF、TXT、Markdown,不超过 10 MiB。PDF 会解析文本用于生成问题;扫描件暂不支持 OCR。
          </p>

          <div v-if="selectedResume" class="resume-selected">
            <div class="resume-icon"><FileText :size="18" /></div>
            <div class="resume-main">
              <b>{{ selectedResume.file_name }}</b>
              <small>
                {{ formatBytes(selectedResume.file_size) }} · 已解析
                {{ selectedResume.char_count }} 字
              </small>
            </div>
            <div class="resume-actions">
              <el-button link size="small" @click="openPreview">查看解析内容</el-button>
              <el-button link size="small" @click="selectedResumeId = null">移除</el-button>
              <el-button link size="small" type="danger" @click="deleteResumeFile">删除文件</el-button>
            </div>
          </div>

          <div v-else class="resume-drop" @click="pickFile">
            <Loader2 v-if="uploading" :size="20" class="spin" />
            <UploadCloud v-else :size="20" />
            <div>
              <b>{{ uploading ? '正在解析简历…' : '上传简历文件' }}</b>
              <small>点击选择文件 · PDF / TXT / Markdown</small>
            </div>
          </div>

          <input
            ref="resumeInput"
            type="file"
            accept=".pdf,.txt,.md,.markdown"
            hidden
            @change="onFilePicked"
          />

          <div v-if="uploadError" class="upload-error">{{ uploadError }}</div>

          <div v-if="resumes.length" class="resume-library">
            <span class="library-label">或选择已上传的简历</span>
            <el-select
              v-model="selectedResumeId"
              placeholder="选择简历"
              clearable
              :loading="loadingResumes"
              style="width: 100%"
            >
              <el-option
                v-for="item in resumes"
                :key="item.id"
                :label="`${item.file_name} · ${item.char_count} 字`"
                :value="item.id"
              />
            </el-select>
          </div>
          <p class="section-note no-resume">不上传简历也可以:系统会使用通用问题并结合岗位要求提问。</p>
        </section>

        <section class="card">
          <div class="section-title">岗位描述 JD</div>
          <p class="section-note">粘贴招聘信息,面试官会围绕岗位职责与技术要求提问。</p>
          <el-input
            v-model="form.jd"
            type="textarea"
            :autosize="{ minRows: 4, maxRows: 10 }"
            maxlength="20000"
            show-word-limit
            placeholder="例如:负责后端服务设计与开发,要求熟悉 Python/FastAPI,了解分布式系统……"
          />
        </section>

        <section class="card">
          <div class="section-title">考察范围</div>
          <p class="section-note">可多选;专项面试会集中在这些主题上,不选则按岗位自动覆盖。</p>
          <div class="scope-grid">
            <button
              v-for="scope in SCOPE_OPTIONS"
              :key="scope"
              type="button"
              class="scope-chip"
              :class="{ active: form.scope.includes(scope) }"
              @click="toggleScope(scope)"
            >
              {{ scope }}
            </button>
          </div>
          <div class="custom-scope">
            <el-input
              v-model="form.custom_scope"
              maxlength="120"
              placeholder="自定义主题,例如:向量数据库选型"
              @keyup.enter.prevent="addCustomScope"
            />
            <el-button @click="addCustomScope">添加</el-button>
          </div>
        </section>
      </div>

      <aside class="summary-column">
        <div class="card summary">
          <div class="section-title">面试摘要</div>
          <dl class="summary-list">
            <div>
              <dt>目标岗位</dt>
              <dd>{{ form.job_title.trim() || '未填写' }}</dd>
            </div>
            <div>
              <dt>面试模式</dt>
              <dd>{{ MODE_LABELS[form.interview_mode] }}</dd>
            </div>
            <div>
              <dt>难度 / 风格</dt>
              <dd>
                {{ DIFFICULTY_LABELS[form.difficulty] }} /
                {{ STYLE_LABELS[form.style] }}
              </dd>
            </div>
            <div>
              <dt>题目数量</dt>
              <dd>{{ questionCount }} 题</dd>
            </div>
            <div>
              <dt>考察范围</dt>
              <dd>{{ summaryScope.length ? summaryScope.join('、') : '按岗位自动覆盖' }}</dd>
            </div>
            <div>
              <dt>简历</dt>
              <dd>{{ selectedResume ? selectedResume.file_name : '未使用' }}</dd>
            </div>
          </dl>

          <div class="summary-actions">
            <el-button
              type="primary"
              size="large"
              class="submit"
              :loading="submitting"
              :disabled="!settingsStore.llmReady"
              @click="submit"
            >
              {{ submitting ? '正在生成面试计划…' : '生成面试计划并开始' }}
            </el-button>
            <p class="summary-hint">
              创建后会调用你配置的 LLM 生成结构化面试计划,通常需要 10-30 秒。
            </p>
            <p v-if="!settingsStore.llmReady" class="summary-warning">
              <Paperclip :size="13" /> LLM 未配置,请先前往设置。
            </p>
          </div>
        </div>
      </aside>
    </div>

    <el-dialog v-model="previewOpen" title="简历解析内容" width="720px">
      <div v-if="previewLoading" class="preview-loading">
        <Loader2 :size="18" class="spin" /> 正在加载…
      </div>
      <template v-else-if="previewResume">
        <div class="preview-meta">
          {{ previewResume.file_name }} · {{ previewResume.char_count }} 字
        </div>
        <pre class="preview-text">{{ previewResume.extracted_text }}</pre>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.btn-icon {
  margin-right: 6px;
}

.form-alert {
  margin-bottom: 16px;
}

.alert-link {
  font-weight: 600;
  text-decoration: underline;
}

.create-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: 20px;
  align-items: start;
}

.form-column {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.field-grid {
  display: grid;
  gap: 16px;
  margin-top: 16px;

  &.three {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  &.two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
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
    margin-left: 5px;
    font-style: normal;
    font-weight: 400;
    font-size: 11px;
    color: $il-text-muted;
  }
}

.field-label {
  font-size: 12.5px;
  font-weight: 500;
  color: $il-text-secondary;
  margin-bottom: 7px;
}

.field > .hint {
  font-size: 11.5px;
  color: $il-text-muted;
}

.mode-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.option-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  border: 1px solid $il-border;
  border-radius: 8px;
  background: $il-surface;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;

  b {
    font-size: 13px;
    font-weight: 600;
    color: $il-text;
  }
  small {
    font-size: 11.5px;
    color: $il-text-muted;
    line-height: 1.5;
  }

  &:hover {
    border-color: #c6cfdf;
  }

  &.active {
    border-color: $il-brand;
    background: $il-brand-soft;

    b {
      color: $il-brand;
    }
  }
}

.segmented {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 6px;

  button {
    padding: 6px 13px;
    border: 1px solid $il-border;
    border-radius: 7px;
    background: $il-surface;
    color: $il-text-secondary;
    font-size: 12.5px;
    cursor: pointer;
    transition: all 0.15s ease;

    &:hover {
      border-color: #c6cfdf;
    }

    &.active {
      background: $il-brand;
      border-color: $il-brand;
      color: #fff;
      font-weight: 500;
    }
  }
}

.custom-count {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
}

.advanced {
  margin-top: 18px;
  border-top: 1px solid $il-border;

  :deep(.el-collapse-item__header) {
    font-size: 13px;
    color: $il-text-secondary;
    height: 44px;
    border-bottom: 0;
  }
  :deep(.el-collapse-item__wrap) {
    border-bottom: 0;
  }
  :deep(.el-collapse-item__content) {
    padding-bottom: 4px;
  }
}

.resume-selected {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
  padding: 13px 14px;
  border: 1px solid #dbe3f4;
  border-radius: 9px;
  background: #f8faff;
}

.resume-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  flex: 0 0 36px;
  border-radius: 8px;
  background: $il-brand-soft;
  color: $il-brand;
}

.resume-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;

  b {
    font-size: 13px;
    font-weight: 600;
    @include il-ellipsis;
  }

  small {
    font-size: 11.5px;
    color: $il-text-muted;
  }
}

.resume-actions {
  display: flex;
  gap: 2px;
  flex-shrink: 0;
}

.resume-drop {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
  padding: 18px;
  border: 1px dashed $il-border-strong;
  border-radius: 9px;
  background: $il-surface-alt;
  color: $il-text-secondary;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;

  div {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  b {
    font-size: 13px;
    font-weight: 600;
    color: $il-text;
  }

  small {
    font-size: 11.5px;
    color: $il-text-muted;
  }

  &:hover {
    border-color: $il-brand;
    background: #f8faff;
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

.upload-error {
  margin-top: 10px;
  font-size: 12px;
  color: $il-danger;
}

.resume-library {
  margin-top: 14px;

  .library-label {
    display: block;
    margin-bottom: 6px;
    font-size: 11.5px;
    color: $il-text-muted;
  }
}

.no-resume {
  margin-top: 10px;
}

.scope-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
}

.scope-chip {
  padding: 5px 12px;
  border: 1px solid $il-border;
  border-radius: 20px;
  background: $il-surface;
  color: $il-text-secondary;
  font-size: 12.5px;
  cursor: pointer;
  transition: all 0.15s ease;

  &:hover {
    border-color: #c6cfdf;
  }

  &.active {
    background: $il-brand-soft;
    border-color: #b9c7e6;
    color: $il-brand;
    font-weight: 500;
  }
}

.custom-scope {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

.summary-column {
  position: sticky;
  top: 24px;
}

.summary {
  padding: 22px;
}

.summary-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin: 16px 0 18px;

  > div {
    display: flex;
    gap: 12px;
    font-size: 12.5px;
    line-height: 1.5;
  }

  dt {
    flex: 0 0 72px;
    color: $il-text-muted;
  }

  dd {
    margin: 0;
    color: $il-text;
    overflow-wrap: anywhere;
  }
}

.summary-actions {
  padding-top: 16px;
  border-top: 1px solid $il-border;
}

.submit {
  width: 100%;
}

.summary-hint {
  margin-top: 10px;
  font-size: 11.5px;
  color: $il-text-muted;
  line-height: 1.6;
}

.summary-warning {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 8px;
  font-size: 12px;
  color: $il-warning;
}

.preview-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  color: $il-text-muted;
  font-size: 13px;
  padding: 20px 0;
}

.preview-meta {
  font-size: 12px;
  color: $il-text-muted;
  margin-bottom: 10px;
}

.preview-text {
  max-height: 52vh;
  overflow: auto;
  margin: 0;
  padding: 14px;
  border: 1px solid $il-border;
  border-radius: 8px;
  background: $il-surface-alt;
  font-family: $il-mono;
  font-size: 12px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

@media (max-width: 1180px) {
  .create-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .summary-column {
    position: static;
  }
}
</style>
