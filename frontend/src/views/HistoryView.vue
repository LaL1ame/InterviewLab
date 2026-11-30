<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { RotateCw, Search, Trash2 } from 'lucide-vue-next'
import { api, ApiError } from '@/api'
import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
import StatusTag from '@/components/StatusTag.vue'
import { DIFFICULTY_LABELS, MODE_LABELS } from '@/constants'
import type { Interview, InterviewSummary } from '@/types'
import { formatDate, formatDateTime } from '@/utils/format'

const router = useRouter()

const filters = reactive({
  job: '',
  status: '',
  dates: [] as string[],
})
const items = ref<InterviewSummary[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const loading = ref(false)
const error = ref('')
const applied = ref(false)

const transcriptOpen = ref(false)
const transcriptLoading = ref(false)
const transcript = ref<Interview | null>(null)

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const data = await api.listInterviews({
      job: filters.job.trim() || undefined,
      status: filters.status || undefined,
      date_from: filters.dates?.[0] || undefined,
      date_to: filters.dates?.[1] || undefined,
      limit: pageSize,
      offset: (page.value - 1) * pageSize,
    })
    items.value = data.items
    total.value = data.total
    if (!data.total && page.value > 1) {
      page.value = 1
    }
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载历史记录失败'
  } finally {
    loading.value = false
  }
}

function applyFilters(): void {
  applied.value = true
  page.value = 1
  void load()
}

function resetFilters(): void {
  filters.job = ''
  filters.status = ''
  filters.dates = []
  applied.value = false
  page.value = 1
  void load()
}

watch(page, () => {
  void load()
})

onMounted(load)

function openRecord(item: InterviewSummary): void {
  if (item.has_report || ['COMPLETED', 'FAILED'].includes(item.status)) {
    void router.push(`/interviews/${item.id}/report`)
  } else {
    void router.push(`/interviews/${item.id}`)
  }
}

async function openTranscript(item: InterviewSummary): Promise<void> {
  transcriptOpen.value = true
  transcriptLoading.value = true
  transcript.value = null
  try {
    transcript.value = await api.getInterview(item.id)
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '加载对话失败')
    transcriptOpen.value = false
  } finally {
    transcriptLoading.value = false
  }
}

async function remove(item: InterviewSummary): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `删除「${item.job_title}」的面试记录?对话与报告都会被移除,且无法恢复。`,
      '删除面试记录',
      { type: 'warning', confirmButtonText: '删除' },
    )
  } catch {
    return
  }
  try {
    await api.deleteInterview(item.id)
    ElMessage.success('面试记录已删除')
    if (items.value.length === 1 && page.value > 1) {
      page.value -= 1
    } else {
      await load()
    }
  } catch (err) {
    ElMessage.error(err instanceof ApiError ? err.message : '删除失败')
  }
}

function scoreClass(score: number | null): string {
  if (score === null) return ''
  if (score >= 80) return 'is-success'
  if (score >= 60) return 'is-warning'
  return 'is-danger'
}
</script>

<template>
  <div class="page">
    <PageHeader
      eyebrow="History"
      title="历史面试"
      description="所有面试记录都保存在本地数据库中,可随时复盘、导出报告或继续训练。"
    >
      <template #actions>
        <el-button @click="load"><RotateCw :size="14" class="btn-icon" /> 刷新</el-button>
        <el-button type="primary" @click="router.push('/interviews/new')">新建面试</el-button>
      </template>
    </PageHeader>

    <section class="card filters">
      <el-input
        v-model="filters.job"
        placeholder="按岗位筛选"
        clearable
        class="filter-job"
        @keyup.enter="applyFilters"
      >
        <template #prefix><Search :size="14" /></template>
      </el-input>
      <el-select v-model="filters.status" placeholder="全部状态" clearable class="filter-status">
        <el-option value="CREATED" label="待开始" />
        <el-option value="IN_PROGRESS" label="进行中" />
        <el-option value="PAUSED" label="已暂停" />
        <el-option value="COMPLETED" label="已完成" />
        <el-option value="FAILED" label="报告生成失败" />
      </el-select>
      <el-date-picker
        v-model="filters.dates"
        type="daterange"
        value-format="YYYY-MM-DD"
        range-separator="至"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        class="filter-date"
      />
      <el-button type="primary" plain @click="applyFilters">筛选</el-button>
      <el-button link @click="resetFilters">重置</el-button>
    </section>

    <el-alert v-if="error" type="error" :title="error" :closable="false" show-icon class="list-alert" />

    <section class="card table-card">
      <el-table v-loading="loading" :data="items" style="width: 100%" empty-text=" ">
        <el-table-column label="面试时间" width="160">
          <template #default="{ row }">
            <div class="date-cell">
              <span>{{ formatDate(row.created_at) }}</span>
              <small>{{ formatDateTime(row.created_at).slice(11) }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="岗位" min-width="230">
          <template #default="{ row }">
            <div class="job-cell">
              <b>{{ row.job_title }}</b>
              <small>
                {{ row.company || '未指定公司' }} ·
                {{ MODE_LABELS[row.interview_mode] ?? row.interview_mode }} ·
                {{ DIFFICULTY_LABELS[row.difficulty] ?? row.difficulty }}
              </small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="题量" width="90">
          <template #default="{ row }">
            <span class="mono">{{ row.answered_count }}/{{ row.total_questions }}</span>
          </template>
        </el-table-column>
        <el-table-column label="评分" width="90">
          <template #default="{ row }">
            <span
              v-if="row.overall_score !== null"
              class="score"
              :class="scoreClass(row.overall_score)"
            >
              {{ row.overall_score }}
            </span>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="130">
          <template #default="{ row }">
            <StatusTag :status="row.status" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openRecord(row)">
              {{ row.has_report ? '查看报告' : ['COMPLETED', 'FAILED'].includes(row.status) ? '报告' : '继续面试' }}
            </el-button>
            <el-button link @click="openTranscript(row)">对话</el-button>
            <el-button link type="danger" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <EmptyState
            :title="applied ? '没有匹配的面试记录' : '还没有面试记录'"
            :description="
              applied
                ? '尝试调整岗位、状态或日期筛选条件。'
                : '创建第一场模拟面试,记录会自动保存在这里。'
            "
          >
            <template #action>
              <el-button
                v-if="!applied"
                size="small"
                type="primary"
                @click="router.push('/interviews/new')"
              >
                新建面试
              </el-button>
              <el-button v-else size="small" @click="resetFilters">清除筛选</el-button>
            </template>
          </EmptyState>
        </template>
      </el-table>

      <div v-if="total > pageSize" class="pagination">
        <el-pagination
          v-model:current-page="page"
          background
          layout="prev, pager, next, total"
          :page-size="pageSize"
          :total="total"
        />
      </div>
    </section>

    <el-dialog v-model="transcriptOpen" title="面试对话记录" width="760px">
      <div v-if="transcriptLoading" class="transcript-loading">正在加载对话…</div>
      <template v-else-if="transcript">
        <div class="transcript-meta">
          {{ transcript.job_title }} ·
          {{ formatDateTime(transcript.started_at ?? transcript.created_at) }} ·
          {{ transcript.messages.length }} 条消息
        </div>
        <div class="transcript">
          <template v-for="message in transcript.messages" :key="message.id">
            <div v-if="message.message_type === 'transition'" class="t-transition">
              {{ message.content }}
            </div>
            <div v-else class="t-row" :class="message.role">
              <span class="t-role">{{ message.role === 'interviewer' ? '面试官' : '候选人' }}</span>
              <div class="t-content">
                <span v-if="message.message_type === 'follow_up'" class="il-tag is-brand">追问</span>
                {{ message.content }}
              </div>
            </div>
          </template>
          <p v-if="!transcript.messages.length" class="muted">暂无对话。</p>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.btn-icon {
  margin-right: 5px;
}

.filters {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
  padding: 14px 16px;
  flex-wrap: wrap;
}

.filter-job {
  width: 220px;
}

.filter-status {
  width: 150px;
}

.filter-date {
  width: 280px;
}

.list-alert {
  margin-bottom: 14px;
}

.table-card {
  padding: 6px 14px 14px;
}

.date-cell {
  display: flex;
  flex-direction: column;
  line-height: 1.4;

  span {
    font-size: 13px;
    color: $il-text;
  }

  small {
    font-size: 11px;
    color: $il-text-muted;
  }
}

.job-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;

  b {
    font-size: 13px;
    font-weight: 600;
    color: $il-text;
  }

  small {
    font-size: 11.5px;
    color: $il-text-muted;
    @include il-ellipsis;
  }
}

.score {
  font-size: 15px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;

  &.is-success {
    color: $il-success;
  }
  &.is-warning {
    color: $il-warning;
  }
  &.is-danger {
    color: $il-danger;
  }
}

.muted {
  color: $il-text-muted;
}

.mono {
  font-family: $il-mono;
  font-size: 12.5px;
}

.pagination {
  display: flex;
  justify-content: flex-end;
  padding: 14px 4px 2px;
}

.transcript-loading {
  padding: 30px 0;
  text-align: center;
  color: $il-text-muted;
  font-size: 13px;
}

.transcript-meta {
  margin-bottom: 12px;
  font-size: 12px;
  color: $il-text-muted;
}

.transcript {
  max-height: 58vh;
  overflow-y: auto;
  padding: 4px 2px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.t-row {
  display: flex;
  gap: 10px;
  font-size: 13px;
  line-height: 1.7;

  &.candidate .t-role {
    color: $il-brand;
  }
}

.t-role {
  flex: 0 0 52px;
  font-size: 11.5px;
  color: $il-text-muted;
  padding-top: 1px;
}

.t-content {
  flex: 1;
  padding: 8px 11px;
  border-radius: 8px;
  background: $il-surface-alt;
  border: 1px solid $il-border;
  white-space: pre-wrap;
  overflow-wrap: anywhere;

  .il-tag {
    margin-right: 6px;
  }
}

.t-transition {
  text-align: center;
  font-size: 11.5px;
  color: $il-text-muted;
}
</style>
