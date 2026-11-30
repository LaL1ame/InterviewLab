import {
  Bot,
  Braces,
  FileSearch,
  GraduationCap,
  Layers,
  ListChecks,
  Wrench,
} from 'lucide-vue-next'
import type { Component } from 'vue'

export const SCOPE_OPTIONS = [
  'Python',
  '数据结构与算法',
  '操作系统',
  '计算机网络',
  '数据库',
  'Web 后端',
  'FastAPI',
  'AI 大模型应用',
  'RAG',
  'Agent',
  'LangChain',
  'LangGraph',
  'MCP',
  '项目经验',
  '简历深度挖掘',
  '系统设计',
]

export const DIFFICULTY_OPTIONS = [
  { value: 'junior', label: '初级', hint: '基础理解与常用 API' },
  { value: 'mid', label: '中级', hint: '设计取舍与项目细节' },
  { value: 'senior', label: '高级', hint: '复杂场景与深度原理' },
]

export const STYLE_OPTIONS = [
  { value: 'friendly', label: '友好', hint: '语气自然,不施压' },
  { value: 'standard', label: '标准', hint: '常规技术面试节奏' },
  { value: 'strict', label: '严格', hint: '质疑模糊表述与缺乏证据的回答' },
]

export const MODE_OPTIONS = [
  { value: 'comprehensive', label: '综合面试', hint: '基础 + 项目 + 岗位要求' },
  { value: 'specialized', label: '专项面试', hint: '聚焦所选范围' },
  { value: 'project', label: '项目拷打', hint: '围绕简历项目逐层深挖' },
]

export const STATUS_META: Record<string, { label: string; tone: string }> = {
  CREATED: { label: '待开始', tone: 'is-brand' },
  IN_PROGRESS: { label: '进行中', tone: 'is-warning' },
  PAUSED: { label: '已暂停', tone: 'is-warning' },
  COMPLETED: { label: '已完成', tone: 'is-success' },
  FAILED: { label: '报告生成失败', tone: 'is-danger' },
}

export const DIMENSION_LABELS: Record<string, string> = {
  professional: '专业知识',
  depth: '技术深度',
  project: '项目理解',
  expression: '逻辑表达',
  analysis: '问题分析',
  engineering: '工程实践',
}

export const DIMENSION_ORDER = [
  'professional',
  'depth',
  'project',
  'expression',
  'analysis',
  'engineering',
]

export const MODE_LABELS: Record<string, string> = Object.fromEntries(
  MODE_OPTIONS.map((option) => [option.value, option.label]),
)

export const DIFFICULTY_LABELS: Record<string, string> = Object.fromEntries(
  DIFFICULTY_OPTIONS.map((option) => [option.value, option.label]),
)

export const STYLE_LABELS: Record<string, string> = Object.fromEntries(
  STYLE_OPTIONS.map((option) => [option.value, option.label]),
)

export interface TrainingPreset {
  key: string
  title: string
  description: string
  icon: Component
  jobTitle: string
  mode: string
  scope: string[]
  questions: number
}

export const TRAINING_PRESETS: TrainingPreset[] = [
  {
    key: 'resume',
    title: '简历专项面试',
    description: '围绕简历中的项目与技能逐层追问',
    icon: FileSearch,
    jobTitle: '后端开发工程师',
    mode: 'comprehensive',
    scope: ['简历深度挖掘', '项目经验'],
    questions: 8,
  },
  {
    key: 'python-backend',
    title: 'Python 后端面试',
    description: 'Python 语言、Web 后端与数据库',
    icon: Braces,
    jobTitle: 'Python 后端工程师',
    mode: 'specialized',
    scope: ['Python', 'FastAPI', 'Web 后端', '数据库'],
    questions: 10,
  },
  {
    key: 'ai-app',
    title: 'AI 应用开发面试',
    description: '大模型应用与 RAG 工程实践',
    icon: Bot,
    jobTitle: 'AI 应用开发工程师',
    mode: 'specialized',
    scope: ['AI 大模型应用', 'RAG'],
    questions: 10,
  },
  {
    key: 'agent',
    title: 'Agent 开发面试',
    description: 'Agent 架构、工具调用与编排框架',
    icon: Layers,
    jobTitle: 'Agent 开发工程师',
    mode: 'specialized',
    scope: ['Agent', 'LangChain', 'LangGraph', 'MCP'],
    questions: 10,
  },
  {
    key: 'fundamentals',
    title: '基础知识面试',
    description: '算法、操作系统与计算机网络',
    icon: GraduationCap,
    jobTitle: '校招 / 初级工程师',
    mode: 'specialized',
    scope: ['数据结构与算法', '操作系统', '计算机网络'],
    questions: 12,
  },
  {
    key: 'project',
    title: '项目深度拷打',
    description: '设计取舍、故障处理与性能验证',
    icon: Wrench,
    jobTitle: '项目深度拷打',
    mode: 'project',
    scope: ['项目经验'],
    questions: 8,
  },
  {
    key: 'custom',
    title: '自定义面试',
    description: '从零配置岗位、范围与难度',
    icon: ListChecks,
    jobTitle: '',
    mode: 'comprehensive',
    scope: [],
    questions: 8,
  },
]

export function getPreset(key: unknown): TrainingPreset | null {
  if (typeof key !== 'string') return null
  return TRAINING_PRESETS.find((preset) => preset.key === key) ?? null
}
