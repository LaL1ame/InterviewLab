<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Plus } from 'lucide-vue-next'
import { api, ApiError } from '@/api'
import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
import StatusTag from '@/components/StatusTag.vue'
import DimensionBars from '@/components/DimensionBars.vue'
import { DIFFICULTY_LABELS, MODE_LABELS, TRAINING_PRESETS } from '@/constants'
import type { DashboardStats, InterviewSummary } from '@/types'
import { formatDate, formatRelative } from '@/utils/format'

const router = useRouter()
const stats = ref<DashboardStats | null>(null)
const loading = ref(true)
const error = ref('')

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    stats.value = await api.dashboard()
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载工作台失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)

const cards = computed(() => {
  const data = stats.value
  return [
    {
      label: '累计面试',
      value: data?.total_interviews ?? 0,
      hint: '全部保存在本地',
    },
    {
      label: '已完成面试',
      value: data?.completed_interviews ?? 0,
      hint: `${data?.total_questions_answered ?? 0} 次有效回答`,
    },
    {
      label: '平均评分',
      value: data?.average_score ?? '—',
      hint: data?.average_score ? '来自真实面试报告' : '完成面试后生成',
    },
    {
      label: '上次训练',
      value: data?.last_training_at ? formatRelative(data.last_training_at) : '—',
      hint: data?.last_training_at ? formatDate(data.last_training_at) : '还没有开始训练',
    },
  ]
})

function startTraining(presetKey: string): void {
  void router.push({ path: '/interviews/new', query: { preset: presetKey } })
}

function openInterview(item: InterviewSummary): void {
  if (item.status === 'IN_PROGRESS' || item.status === 'PAUSED' || item.status === 'CREATED') {
    void router.push(`/interviews/${item.id}`)
  } else {
    void router.push(`/interviews/${item.id}/report`)
  }
}
</script>

<template>
  <div class="page">
    <PageHeader
      eyebrow="Dashboard"
      title="工作台"
      description="准备好开始今天的训练了吗?真实的面试模拟,从上传简历与选择岗位开始。"
    >
      <template #actions>
        <el-button type="primary" @click="router.push('/interviews/new')">
          <Plus :size="16" class="btn-icon" /> 新建面试
        </el-button>
      </template>
    </PageHeader>

    <div v-if="error" class="card error-card">
      <el-alert type="error" :closable="false" :title="error" />
      <el-button class="retry" @click="load">重新加载</el-button>
    </div>

    <el-skeleton v-else-if="loading" :rows="8" animated class="card skeleton-card" />

    <template v-else>
      <div class="stat-grid">
        <div v-for="card in cards" :key="card.label" class="stat-card">
          <span class="stat-label">{{ card.label }}</span>
          <strong class="stat-value">{{ card.value }}</strong>
          <span class="stat-hint">{{ card.hint }}</span>
        </div>
      </div>

      <section class="card training-card">
        <div class="section-head">
          <div>
            <div class="section-title">快速训练</div>
            <p class="section-note">选择一个场景,系统会自动带入岗位、考察范围与题量,仍可自由调整。</p>
          </div>
        </div>
        <div class="preset-grid">
          <button
            v-for="preset in TRAINING_PRESETS"
            :key="preset.key"
            class="preset"
            type="button"
            @click="startTraining(preset.key)"
          >
            <span class="preset-icon"><component :is="preset.icon" :size="18" :stroke-width="1.8" /></span>
            <span class="preset-text">
              <b>{{ preset.title }}</b>
              <small>{{ preset.description }}</small>
            </span>
            <ArrowRight :size="15" class="preset-arrow" />
          </button>
        </div>
      </section>

      <div class="bottom-grid">
        <section class="card recent-card">
          <div class="section-head">
            <div>
              <div class="section-title">最近面试</div>
              <p class="section-note">继续上一次面试,或查看已生成的报告。</p>
            </div>
            <router-link to="/history" class="link">全部记录 →</router-link>
          </div>

          <div v-if="stats?.recent.length" class="recent-list">
            <button
              v-for="item in stats.recent"
              :key="item.id"
              type="button"
              class="recent-row"
              @click="openInterview(item)"
            >
              <div class="recent-main">
                <b>{{ item.job_title }}</b>
                <small>
                  {{ formatDate(item.created_at) }} ·
                  {{ MODE_LABELS[item.interview_mode] ?? item.interview_mode }} ·
                  {{ DIFFICULTY_LABELS[item.difficulty] ?? item.difficulty }} ·
                  {{ item.answered_count }}/{{ item.total_questions }} 题
                </small>
              </div>
              <div class="recent-side">
                <span v-if="item.overall_score !== null" class="score">{{ item.overall_score }}</span>
                <StatusTag :status="item.status" />
              </div>
            </button>
          </div>
          <EmptyState
            v-else
            compact
            title="还没有面试记录"
            description="点击上方「新建面试」或选择一个快速训练场景,开始第一场模拟面试。"
          >
            <template #action>
              <el-button size="small" type="primary" @click="router.push('/interviews/new')">
                创建第一场面试
              </el-button>
            </template>
          </EmptyState>
        </section>

        <section class="card dimension-card">
          <div class="section-head">
            <div>
              <div class="section-title">能力维度</div>
              <p class="section-note">基于历史报告的平均表现。</p>
            </div>
          </div>
          <DimensionBars :dimensions="stats?.dimension_averages ?? {}" />
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped lang="scss">
@use '@/styles/tokens' as *;

.btn-icon {
  margin-right: 6px;
}

.error-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  align-items: flex-start;
}

.retry {
  align-self: flex-start;
}

.skeleton-card {
  padding: 24px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.stat-card {
  @include il-card;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px 20px;
}

.stat-label {
  font-size: 12.5px;
  color: $il-text-muted;
}

.stat-value {
  font-size: 26px;
  font-weight: 650;
  letter-spacing: -0.4px;
  line-height: 1.2;
  color: $il-text;
}

.stat-hint {
  font-size: 11.5px;
  color: $il-text-muted;
}

.training-card {
  margin-bottom: 20px;
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.link {
  font-size: 12.5px;
  color: $il-brand;
  white-space: nowrap;

  &:hover {
    text-decoration: underline;
  }
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.preset {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 14px;
  text-align: left;
  border: 1px solid $il-border;
  border-radius: 9px;
  background: $il-surface;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;

  &:hover {
    border-color: #c6cfdf;
    background: #fbfcfe;
    box-shadow: $il-shadow-sm;

    .preset-arrow {
      opacity: 1;
      transform: translateX(2px);
    }
  }
}

.preset-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: 0 0 34px;
  border-radius: 8px;
  background: $il-brand-soft;
  color: $il-brand;
}

.preset-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;

  b {
    font-size: 13px;
    font-weight: 600;
    color: $il-text;
  }

  small {
    font-size: 11.5px;
    line-height: 1.5;
    color: $il-text-muted;
  }
}

.preset-arrow {
  position: absolute;
  right: 10px;
  bottom: 10px;
  color: $il-text-muted;
  opacity: 0;
  transition: opacity 0.15s ease, transform 0.15s ease;
}

.bottom-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.recent-list {
  display: flex;
  flex-direction: column;
  margin: 0 -10px;
}

.recent-row {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 11px 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  cursor: pointer;
  text-align: left;

  &:hover {
    background: $il-surface-alt;
  }

  & + & {
    border-top: 1px solid #f1f3f6;
  }
}

.recent-main {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  flex: 1;

  b {
    font-size: 13.5px;
    font-weight: 600;
    color: $il-text;
    @include il-ellipsis;
  }

  small {
    font-size: 11.5px;
    color: $il-text-muted;
    @include il-ellipsis;
  }
}

.recent-side {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.score {
  font-size: 16px;
  font-weight: 650;
  color: $il-brand;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 1280px) {
  .preset-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
