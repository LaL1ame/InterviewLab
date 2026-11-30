export type InterviewStatus = 'CREATED' | 'IN_PROGRESS' | 'PAUSED' | 'COMPLETED' | 'FAILED'

export interface Question {
  id: number
  sequence: number
  question: string
  topic: string
  dimension: string
  difficulty: string
  source: string
  objective: string
  status: string
  follow_up_count: number
}

export interface Message {
  id: number
  question_id: number | null
  role: 'interviewer' | 'candidate' | 'system'
  content: string
  message_type: string
  created_at: string
}

export interface InterviewSummary {
  id: number
  candidate_name: string | null
  job_title: string
  company: string | null
  interview_mode: string
  difficulty: string
  style: string
  total_questions: number
  status: InterviewStatus
  created_at: string
  started_at: string | null
  completed_at: string | null
  overall_score: number | null
  answered_count: number
  has_report: boolean
}

export interface Interview extends InterviewSummary {
  jd: string | null
  scope: string[]
  custom_scope: string | null
  duration_minutes: number | null
  follow_up_limit: number
  max_follow_up_depth: number
  plan_summary: string | null
  current_question_id: number | null
  is_processing: boolean
  fail_reason: string | null
  resume_id: number | null
  resume_file_name: string | null
  questions: Question[]
  messages: Message[]
}

export interface InterviewCreatePayload {
  candidate_name?: string | null
  job_title: string
  company?: string | null
  interview_mode: string
  difficulty: string
  style: string
  total_questions: number
  duration_minutes?: number | null
  resume_id?: number | null
  jd?: string | null
  scope: string[]
  custom_scope?: string | null
  follow_up_limit?: number
  max_follow_up_depth?: number
}

export interface InterviewList {
  items: InterviewSummary[]
  total: number
}

export interface Resume {
  id: number
  file_name: string
  file_size: number
  char_count: number
  created_at: string
  extracted_text: string
  preview: string
}

export interface LlmSettings {
  base_url: string
  model: string
  temperature: number
  has_api_key: boolean
  api_key_masked: string
}

export interface InterviewDefaults {
  difficulty: string
  style: string
  total_questions: number
  auto_speak: boolean
  speech_rate: number
  voice_mode: 'text' | 'voice'
  follow_up_limit: number
  max_follow_up_depth: number
}

export interface Settings {
  llm: LlmSettings
  interview: InterviewDefaults
}

export interface SettingsUpdate {
  llm?: {
    base_url?: string
    api_key?: string
    model?: string
    temperature?: number
  }
  interview?: Partial<InterviewDefaults>
  clear_api_key?: boolean
}

export interface TestLlmResult {
  ok: boolean
  latency_ms: number
  model: string
  base_url: string
  message: string
}

export interface Health {
  status: string
  db: string
  llm_configured: boolean
  version: string
  data_dir: string
}

export interface ReportEvaluation {
  score: number
  accuracy: number
  completeness: number
  depth: number
  logic: number
  answered: boolean
  strengths: string[]
  weaknesses: string[]
}

export interface ReportReview {
  sequence: number
  score: number
  strengths: string[]
  gaps: string[]
  reference_answer: string
  knowledge_points: string[]
  suggestions: string[]
}

export interface ReportItem {
  sequence: number
  question: string
  topic: string
  dimension: string
  difficulty: string
  source: string
  follow_up_count: number
  answers: string[]
  follow_ups: string[]
  evaluation: ReportEvaluation | null
  review: ReportReview | null
}

export interface Report {
  id: number
  interview_id: number
  overall_score: number
  summary: string
  strengths: string[]
  weaknesses: string[]
  dimensions: Record<string, number>
  improvement_plan: {
    knowledge_points?: string[]
    retry_questions?: string[]
    project_weaknesses?: string[]
    next_training?: string[]
    weekly_plan?: string[]
  }
  created_at: string
  interview: {
    id: number
    candidate_name: string | null
    job_title: string
    company: string | null
    interview_mode: string
    difficulty: string
    style: string
    total_questions: number
    scope: string[]
    created_at: string | null
    started_at: string | null
    completed_at: string | null
  }
  items: ReportItem[]
}

export interface DashboardStats {
  total_interviews: number
  completed_interviews: number
  reports_count: number
  average_score: number | null
  last_training_at: string | null
  total_questions_answered: number
  recent: InterviewSummary[]
  dimension_averages: Record<string, number>
}

export interface DataStats {
  data_dir: string
  database_size: number
  uploads_size: number
  interviews: number
  resumes: number
  messages: number
}

export interface StreamHandlers {
  onStatus?: (data: { phase: string; text: string }) => void
  onDelta?: (data: { text: string }) => void
  onQuestion?: (data: {
    id: number
    sequence: number
    topic: string
    dimension: string
    difficulty: string
    objective: string
    follow_up_count: number
    is_follow_up: boolean
    text: string
  }) => void
  onProgress?: (data: { answered: number; total: number; current_sequence: number | null; status: string }) => void
  onCompleted?: (data: { message: string }) => void
  onError?: (data: { message: string }) => void
  onDone?: () => void
}
