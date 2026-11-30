<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowLeft,
  Clipboard,
  Download,
  FileCode2,
  FileText,
  Loader2,
  RefreshCw,
  Trash2,
} from 'lucide-vue-next'
import { api, ApiError } from '@/api'
import DimensionBars from '@/components/DimensionBars.vue'
import ScoreRing from '@/components/ScoreRing.vue'
import { DIFFICULTY_LABELS, MODE_LABELS } from '@/constants'
import type { Interview, Report } from '@/types'
import { formatDate, formatDateTime } from '@/utils/format'
import { downloadText, reportToHtml, reportToMarkdown } from '@/utils/report'

const route = useRoute()
const router = useRouter()
const interviewId = Number(route.params.id)

const report = ref<Report | null>(null)
const interview = ref<Interview | null>(null)
const loading = ref(true)
const error = ref('')
const generating = ref(false)
const needGenerate = ref(false)

const canGenerate = computed(
  () =>
    interview.value !== null &&
    ['COMPLETED', 'FAILED'].includes(interview.value.status) &&
    !report.value,
)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    interview.value = await api.getInterview(interviewId)
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载面试失败'
    loading.value = false
    return
  }
  try {
    report.value = await api.getReport(interviewId)
    needGenerate.value = false
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      needGenerate.value = canGenerate.value
    } else {
      error.value = err instanceof ApiError ? err.message : '加载报告失败'
    }
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function generate(): Promise<void> {
  if (generating.value) return
  generating.value = true
  error.value = ''
  try {
    report.value = await api.finishInterview(interviewId)
    needGenerate.value = false
    ElMessage.success('面试报告已生成')
    interview.value = await api.getInterview(interviewId)
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '报告生成失败'
  } finally {
    generating.value = false
  }
}

const meta = computed(() => report.value?.interview ?? null)

const filenameBase = computed(() => {
  const job = meta.value?.job_title || '模拟面试'
  const date = formatDate(meta.value?.created_at ?? report.value?.created_at)
  return `${job}-面试报告-${date}`
})

async function copyMarkdown(): Promise<void> {
  if (!report.value) return
  try {
    await navigator.clipboard.writeText(reportToMarkdown(report.value))
    ElMessage.success('报告已复制为 Markdown')
  } catch {
    ElMessage.error('复制失败,请使用「导出 Markdown」。')
  }
}

function exportMarkdown(): void {
  if (!report.value) return
  downloadText(`${filenameBase.value}.md`, reportToMarkdown(report.value), 'text/markdown')
}

function exportHtml(): void {
  if (!report.value) return
  downloadText(`${filenameBase.value}.html`, reportToHtml(report.value), 'text/html')
}

async function removeInterview(): Promise<void> {
  try {
    await ElMessageBox.confirm(
      '删除后该面试的对话与报告都会被移除,且无法恢复。',
      '删除面试记录',
      { type: 'warning', confirmButtonText: '删除' },
    )
  } catch {
    return
  }
  try {
    await api.deleteInterview(interviewId)
    ElMessage.success('面试记录已删除')
    await router.push('/history')
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '删除失败')
  }
}

function levelLabel(score: number): string {
  if (score >= 85) return '优秀'
  if (score >= 75) return '良好'
  if (score >= 60) return '合格'
  return '需要加强'
}

const planGroups = computed(() => {
  const plan = report.value?.improvement_plan
  if (!plan) return []
  return [
    { key: 'knowledge_points', title: '需要补充的知识点', items: plan.knowledge_points ?? [] },
    { key: 'retry_questions', title: '建议重新练习的题目', items: plan.retry_questions ?? [] },
    { key: 'project_weaknesses', title: '项目经历薄弱点', items: plan.project_weaknesses ?? [] },
    { key: 'next_training', title: '下一轮训练方向', items: plan.next_training ?? [] },
    { key: 'weekly_plan', title: '可执行的练习计划', items: plan.weekly_plan ?? [] },
  ]
})
</script>

<template>
  <div class="page report-page">
    <div v-if="loading" class="state">
      <el-skeleton :rows="10" animated />
    </div>

    <div v-else-if="error" class="state">
      <el-alert type="error" :title="error" :closable="false" show-icon />
      <div class="state-actions">
        <el-button @click="load">重新加载</el-button>
        <el-button @click="router.push('/history')">返回历史记录</el-button>
      </div>
    </div>

    <template v-else-if="!report">
      <div class="state card empty-report">
        <template v-if="needGenerate">
          <div class="empty-icon"><Loader2 v-if="generating" :size="24" class="spin" /><FileText v-else :size="24" /></div>
          <h2>面试报告尚未生成</h2>
          <p>
            本场面试已结束。点击下方按钮,系统会基于完整对话记录生成报告(约需 20-60 秒)。
          </p>
          <el-button type="primary" :loading="generating" @click="generate">
            {{ generating ? '正在生成报告…' : '生成面试报告' }}
          </el-button>
        </template>
        <template v-else-if="interview && ['IN_PROGRESS', 'PAUSED', 'CREATED'].includes(interview.status)">
          <div class="empty-icon"><FileText :size="24" /></div>
          <h2>面试尚未结束</h2>
          <p>结束面试后才能生成报告。</p>
          <el-button type="primary" @click="router.push(`/interviews/${interviewId}`)">
            返回面试工作台
          </el-button>
        </template>
        <template v-else>
          <h2>报告不存在</h2>
          <el-button @click="router.push('/history')">返回历史记录</el-button>
        </template>
      </div>
    </template>

    <template v-else>
      <header class="report-header">
        <router-link to="/history" class="back-link"><ArrowLeft :size="15" /> 历史记录</router-link>
        <div class="header-row">
          <div>
            <h1>面试报告</h1>
            <p class="header-meta">
              {{ meta?.job_title }}
              <template v-if="meta?.company"> · {{ meta.company }}</template>
              · {{ formatDateTime(meta?.completed_at ?? report.created_at) }}
            </p>
          </div>
          <div class="header-actions">
            <el-button size="small" @click="copyMarkdown">
              <Clipboard :size="14" class="btn-icon" /> 复制 Markdown
            </el-button>
            <el-button size="small" @click="exportMarkdown">
              <Download :size="14" class="btn-icon" /> Markdown
            </el-button>
            <el-button size="small" @click="exportHtml">
              <FileCode2 :size="14" class="btn-icon" /> HTML
            </el-button>
            <el-button size="small" type="danger" plain @click="removeInterview">
              <Trash2 :size="14" class="btn-icon" /> 删除
            </el-button>
          </div>
        </div>
      </header>

      <section class="card hero">
        <ScoreRing :score="report.overall_score" :size="132" />
        <div class="hero-main">
          <div class="hero-top">
            <span class="il-tag is-brand">{{ levelLabel(report.overall_score) }}</span>
            <span class="il-tag">{{ MODE_LABELS[meta?.interview_mode ?? ''] ?? '面试' }}</span>
            <span class="il-tag">{{ DIFFICULTY_LABELS[meta?.difficulty ?? ''] ?? '' }}</span>
            <span class="il-tag">{{ meta?.total_questions }} 题</span>
          </div>
          <p class="hero-summary">{{ report.summary || '暂无总体评价。' }}</p>
          <div class="hero-flags">
            <span v-if="report.strengths.length">
              <b>优势</b>{{ report.strengths.slice(0, 2).join(';') }}
            </span>
            <span v-if="report.weaknesses.length" class="weak">
              <b>不足</b>{{ report.weaknesses.slice(0, 2).join(';') }}
            </span>
          </div>
        </div>
      </section>

      <div class="report-grid">
        <section class="card">
          <div class="section-title">能力维度</div>
          <p class="section-note">基于面试中每一轮回答的实际表现。</p>
          <div class="dimension-wrap">
            <DimensionBars :dimensions="report.dimensions" />
          </div>
        </section>

        <section class="card">
          <div class="section-title">优势与不足</div>
          <div class="two-lists">
            <div>
              <h4 class="list-title success">优势</h4>
              <ul>
                <li v-for="(item, index) in report.strengths" :key="`s-${index}`">{{ item }}</li>
                <li v-if="!report.strengths.length" class="muted">暂无</li>
              </ul>
            </div>
            <div>
              <h4 class="list-title danger">主要不足</h4>
              <ul>
                <li v-for="(item, index) in report.weaknesses" :key="`w-${index}`">{{ item }}</li>
                <li v-if="!report.weaknesses.length" class="muted">暂无</li>
              </ul>
            </div>
          </div>
        </section>
      </div>

      <section class="card">
        <div class="section-title">改进计划</div>
        <p class="section-note">按照以下计划练习,下一轮会更有针对性。</p>
        <div class="plan-grid">
          <div v-for="group in planGroups" :key="group.key" class="plan-group">
            <h4>{{ group.title }}</h4>
            <ul>
              <li v-for="(item, index) in group.items" :key="index">{{ item }}</li>
              <li v-if="!group.items.length" class="muted">暂无</li>
            </ul>
          </div>
        </div>
      </section>

      <section class="card questions-card">
        <div class="section-title">单题复盘</div>
        <p class="section-note">参考答案与知识点仅在面试结束后展示。</p>

        <el-collapse class="question-collapse">
          <el-collapse-item
            v-for="item in report.items"
            :key="item.sequence"
            :name="String(item.sequence)"
          >
            <template #title>
              <div class="q-title">
                <span class="q-seq">第 {{ item.sequence }} 题</span>
                <span class="q-topic">{{ item.question }}</span>
                <span class="il-tag">{{ item.dimension }}</span>
                <span v-if="item.review" class="q-score">{{ item.review.score }} 分</span>
              </div>
            </template>

            <div class="q-content">
              <div class="q-block">
                <h5>问题</h5>
                <p>{{ item.question }}</p>
              </div>

              <div v-if="item.follow_ups.length" class="q-block">
                <h5>追问</h5>
                <p v-for="(follow, index) in item.follow_ups" :key="index" class="follow">
                  {{ follow }}
                </p>
              </div>

              <div class="q-block">
                <h5>我的回答</h5>
                <p v-for="(answer, index) in item.answers" :key="index" class="answer">
                  {{ answer }}
                </p>
                <p v-if="!item.answers.length" class="muted">本题未作答。</p>
              </div>

              <div v-if="item.evaluation" class="metrics">
                <span>准确度 <b>{{ item.evaluation.accuracy }}/5</b></span>
                <span>完整性 <b>{{ item.evaluation.completeness }}/5</b></span>
                <span>深度 <b>{{ item.evaluation.depth }}/5</b></span>
                <span>逻辑 <b>{{ item.evaluation.logic }}/5</b></span>
                <span class="metric-score">本题得分 <b>{{ item.evaluation.score }}</b></span>
              </div>

              <div v-if="item.review" class="q-review">
                <div v-if="item.review.strengths.length" class="q-block">
                  <h5>表现较好</h5>
                  <p>{{ item.review.strengths.join(';') }}</p>
                </div>
                <div v-if="item.review.gaps.length" class="q-block">
                  <h5>问题与遗漏</h5>
                  <p>{{ item.review.gaps.join(';') }}</p>
                </div>
                <div v-if="item.review.reference_answer" class="q-block reference">
                  <h5>参考回答要点</h5>
                  <p>{{ item.review.reference_answer }}</p>
                </div>
                <div v-if="item.review.knowledge_points.length" class="q-block">
                  <h5>知识点</h5>
                  <div class="tag-wrap">
                    <span
                      v-for="(point, index) in item.review.knowledge_points"
                      :key="index"
                      class="il-tag"
                    >
                      {{ point }}
                    </span>
                  </div>
                </div>
                <div v-if="item.review.suggestions.length" class="q-block">
                  <h5>改进建议</h5>
                  <p>{{ item.review.suggestions.join(';') }}</p>
                </div>
              </div>
            </div>
          </el-collapse-item>
        </el-collapse>
      </section>

      <div class="report-footer">
        <el-button @click="router.push(`/interviews/${interviewId}`)">
          <RefreshCw :size="14" class="btn-icon" /> 返回面试工作台
        </el-button>
        <el-button type="primary" @click="router.push('/interviews/new')">开始下一场训练</el-button>
      </div>
    </template>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.report-page {
  max-width: 1160px;
}

.state {
  padding: 40px;
}

.state-actions {
  margin-top: 16px;
  display: flex;
  gap: 10px;
}

.spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.empty-report {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 64px 24px;
  text-align: center;

  h2 {
    font-size: 17px;
    font-weight: 600;
  }

  p {
    max-width: 460px;
    font-size: 13px;
    color: $il-text-muted;
    line-height: 1.7;
  }
}

.empty-icon {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  border-radius: 50%;
  background: $il-brand-soft;
  color: $il-brand;
}

.report-header {
  margin-bottom: 18px;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 8px;
  font-size: 12px;
  color: $il-text-muted;

  &:hover {
    color: $il-brand;
  }
}

.header-row {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;

  h1 {
    font-size: 23px;
    font-weight: 650;
    letter-spacing: -0.24px;
  }
}

.header-meta {
  margin-top: 5px;
  font-size: 12.5px;
  color: $il-text-muted;
}

.header-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.btn-icon {
  margin-right: 4px;
}

.hero {
  display: flex;
  align-items: center;
  gap: 28px;
  margin-bottom: 16px;
  padding: 24px 26px;
}

.hero-main {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.hero-top {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.hero-summary {
  font-size: 13.5px;
  line-height: 1.8;
  color: $il-text;
  max-width: 780px;
}

.hero-flags {
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12px;
  color: $il-text-secondary;

  span {
    display: flex;
    gap: 8px;
  }

  b {
    flex: 0 0 32px;
    font-weight: 600;
    color: $il-success;
  }

  .weak b {
    color: $il-danger;
  }
}

.report-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr);
  gap: 16px;
  margin-bottom: 16px;
  align-items: start;
}

.dimension-wrap {
  margin-top: 20px;
}

.two-lists {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 22px;
  margin-top: 16px;
}

.list-title {
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 6px;
  letter-spacing: 0.3px;

  &.success {
    color: $il-success;
  }
  &.danger {
    color: $il-danger;
  }
}

ul {
  margin: 0;
  padding-left: 16px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12.5px;
  line-height: 1.65;
  color: $il-text-secondary;
}

.card + .card {
  margin-top: 0;
}

section.card {
  margin-bottom: 16px;
}

.plan-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px 26px;
  margin-top: 16px;
}

.plan-group {
  h4 {
    font-size: 12px;
    font-weight: 600;
    color: $il-text-secondary;
    margin-bottom: 6px;
  }
}

.question-collapse {
  margin-top: 14px;
  border-top: 1px solid $il-border;

  :deep(.el-collapse-item__header) {
    height: auto;
    min-height: 52px;
    padding: 8px 2px;
    line-height: 1.5;
  }

  :deep(.el-collapse-item__content) {
    padding-bottom: 18px;
  }
}

.q-title {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-width: 0;
  padding-right: 12px;

  .q-seq {
    flex: 0 0 auto;
    font-size: 12px;
    font-weight: 600;
    color: $il-brand;
  }

  .q-topic {
    flex: 1;
    min-width: 0;
    font-size: 13px;
    color: $il-text;
    @include il-ellipsis;
  }

  .q-score {
    flex: 0 0 auto;
    font-size: 13px;
    font-weight: 650;
    color: $il-brand;
  }
}

.q-content {
  padding: 4px 2px 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.q-block {
  h5 {
    margin: 0 0 4px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.5px;
    color: $il-text-muted;
  }

  p {
    font-size: 13px;
    line-height: 1.75;
    color: $il-text;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  &.reference {
    padding: 12px 14px;
    border-radius: 8px;
    background: $il-surface-alt;
    border: 1px solid $il-border;
  }
}

.follow {
  color: $il-brand !important;
  font-size: 12.5px !important;
}

.answer {
  padding: 10px 12px;
  border-radius: 8px;
  background: #fbfcfe;
  border: 1px solid #eef1f6;
}

.metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  padding: 10px 12px;
  border-radius: 8px;
  background: $il-surface-alt;
  border: 1px solid $il-border;
  font-size: 12px;
  color: $il-text-muted;

  b {
    color: $il-text;
    font-weight: 600;
    margin-left: 3px;
  }

  .metric-score b {
    color: $il-brand;
    font-size: 14px;
  }
}

.q-review {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 12px;
  border-top: 1px dashed $il-border;
}

.tag-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.report-footer {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 0 20px;
}

.muted {
  color: $il-text-muted;
}

@media (max-width: 1200px) {
  .report-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .plan-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
