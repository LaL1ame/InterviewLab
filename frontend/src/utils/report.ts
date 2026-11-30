import {
  DIFFICULTY_LABELS,
  DIMENSION_LABELS,
  DIMENSION_ORDER,
  MODE_LABELS,
} from '@/constants'
import type { Report } from '@/types'
import { formatDateTime } from './format'

const bullet = (items?: string[]) =>
  items && items.length ? items.map((item) => `- ${item}`).join('\n') : '- 暂无'

export function reportToMarkdown(report: Report): string {
  const interview = report.interview
  const lines: string[] = []
  lines.push('# 模拟面试报告')
  lines.push('')
  lines.push(`- 岗位:${interview.job_title}`)
  if (interview.company) lines.push(`- 公司:${interview.company}`)
  lines.push(`- 面试模式:${MODE_LABELS[interview.interview_mode] ?? interview.interview_mode}`)
  lines.push(`- 难度:${DIFFICULTY_LABELS[interview.difficulty] ?? interview.difficulty}`)
  lines.push(`- 面试时间:${formatDateTime(interview.completed_at ?? interview.created_at)}`)
  lines.push(`- 综合评分:**${report.overall_score} / 100**`)
  lines.push('')
  lines.push('## 总体评价')
  lines.push('')
  lines.push(report.summary || '暂无')
  lines.push('')
  lines.push('## 能力维度')
  lines.push('')
  lines.push('| 维度 | 得分 |')
  lines.push('| --- | --- |')
  for (const key of DIMENSION_ORDER) {
    lines.push(`| ${DIMENSION_LABELS[key]} | ${report.dimensions[key] ?? 0} |`)
  }
  lines.push('')
  lines.push('## 优势')
  lines.push('')
  lines.push(bullet(report.strengths))
  lines.push('')
  lines.push('## 主要不足')
  lines.push('')
  lines.push(bullet(report.weaknesses))
  lines.push('')
  lines.push('## 单题复盘')
  lines.push('')
  for (const item of report.items) {
    lines.push(`### 第 ${item.sequence} 题 · ${item.topic || '综合'}(${item.dimension})`)
    lines.push('')
    lines.push(`**问题:** ${item.question}`)
    lines.push('')
    if (item.follow_ups.length) {
      lines.push('**追问:**')
      item.follow_ups.forEach((text) => lines.push(`- ${text}`))
      lines.push('')
    }
    lines.push('**我的回答:**')
    lines.push(item.answers.length ? item.answers.join('\n\n') : '未作答')
    lines.push('')
    if (item.review) {
      lines.push(`**本题评分:** ${item.review.score} / 100`)
      lines.push('')
      if (item.review.strengths.length) {
        lines.push(`**表现较好:** ${item.review.strengths.join(';')}`)
      }
      if (item.review.gaps.length) {
        lines.push(`**问题与遗漏:** ${item.review.gaps.join(';')}`)
      }
      lines.push('')
      lines.push(`**参考回答要点:** ${item.review.reference_answer || '暂无'}`)
      lines.push('')
      if (item.review.knowledge_points.length) {
        lines.push(`**知识点:** ${item.review.knowledge_points.join('、')}`)
      }
      if (item.review.suggestions.length) {
        lines.push(`**改进建议:** ${item.review.suggestions.join(';')}`)
      }
      lines.push('')
    }
  }
  lines.push('## 改进计划')
  lines.push('')
  const plan = report.improvement_plan
  lines.push('### 需要补充的知识点')
  lines.push(bullet(plan.knowledge_points))
  lines.push('')
  lines.push('### 需要重新练习的题目')
  lines.push(bullet(plan.retry_questions))
  lines.push('')
  lines.push('### 项目薄弱点')
  lines.push(bullet(plan.project_weaknesses))
  lines.push('')
  lines.push('### 下一轮训练方向')
  lines.push(bullet(plan.next_training))
  lines.push('')
  lines.push('### 可执行练习计划')
  lines.push(bullet(plan.weekly_plan))
  lines.push('')
  lines.push('---')
  lines.push('由 InterviewLab 本地生成')
  return lines.join('\n')
}

const escapeHtml = (value: string) =>
  value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')

const listHtml = (items?: string[]) =>
  items && items.length ? `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : '<p class="muted">暂无</p>'

export function reportToHtml(report: Report): string {
  const interview = report.interview
  const dimensions = DIMENSION_ORDER.map(
    (key) => `
      <div class="dim">
        <span>${DIMENSION_LABELS[key]}</span>
        <div class="bar"><i style="width:${Math.min(100, Math.max(0, report.dimensions[key] ?? 0))}%"></i></div>
        <b>${report.dimensions[key] ?? 0}</b>
      </div>`,
  ).join('')

  const items = report.items
    .map(
      (item) => `
      <section class="q">
        <h3>第 ${item.sequence} 题 · ${escapeHtml(item.topic || '综合')}
          <span class="tag">${escapeHtml(item.dimension)}</span>
          ${item.review ? `<span class="score">${item.review.score} 分</span>` : ''}
        </h3>
        <p><b>问题:</b>${escapeHtml(item.question)}</p>
        ${item.follow_ups.length ? `<p><b>追问:</b>${item.follow_ups.map(escapeHtml).join(' / ')}</p>` : ''}
        <p><b>我的回答:</b>${item.answers.length ? escapeHtml(item.answers.join('\n\n')) : '未作答'}</p>
        ${item.review ? `
          <p><b>参考回答要点:</b>${escapeHtml(item.review.reference_answer || '暂无')}</p>
          <p><b>知识点:</b>${item.review.knowledge_points.map(escapeHtml).join('、') || '暂无'}</p>
          <p><b>改进建议:</b>${item.review.suggestions.map(escapeHtml).join(';') || '暂无'}</p>
        ` : ''}
      </section>`,
    )
    .join('')

  const plan = report.improvement_plan
  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>模拟面试报告 · ${escapeHtml(interview.job_title)}</title>
<style>
  body { font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
         color:#141a24; max-width: 860px; margin: 40px auto; padding: 0 24px; line-height:1.7; }
  h1 { font-size: 24px; } h2 { font-size: 18px; margin-top: 32px; border-bottom:1px solid #e6e8ec; padding-bottom:6px; }
  h3 { font-size: 15px; margin-bottom: 8px; }
  .meta { color:#4b5563; font-size: 13px; }
  .hero { display:flex; gap:24px; align-items:center; margin:24px 0; padding:20px; border:1px solid #e6e8ec; border-radius:10px; }
  .big { font-size:44px; font-weight:700; color:#1f3a8a; }
  .dim { display:flex; align-items:center; gap:10px; font-size:13px; margin:6px 0; }
  .dim span { width:76px; color:#4b5563; } .dim b { width:36px; text-align:right; }
  .bar { flex:1; height:8px; background:#eef0f3; border-radius:4px; overflow:hidden; }
  .bar i { display:block; height:100%; background:#1f3a8a; }
  .q { border:1px solid #e6e8ec; border-radius:10px; padding:16px 18px; margin:14px 0; }
  .tag { font-size:11px; background:#eef2f9; color:#1f3a8a; padding:1px 6px; border-radius:4px; font-weight:400; }
  .score { float:right; color:#1f3a8a; font-size:13px; }
  ul { margin:6px 0; padding-left: 20px; } .muted { color:#8a919c; }
  footer { margin-top:40px; color:#8a919c; font-size:12px; }
</style>
</head>
<body>
<h1>模拟面试报告</h1>
<p class="meta">${escapeHtml(interview.job_title)}${interview.company ? ' · ' + escapeHtml(interview.company) : ''} ·
${MODE_LABELS[interview.interview_mode] ?? interview.interview_mode} ·
${DIFFICULTY_LABELS[interview.difficulty] ?? interview.difficulty} ·
${formatDateTime(interview.completed_at ?? interview.created_at)}</p>

<div class="hero">
  <div><div class="big">${report.overall_score}</div><div class="meta">综合评分</div></div>
  <p>${escapeHtml(report.summary || '暂无')}</p>
</div>

<h2>能力维度</h2>
${dimensions}

<h2>优势</h2>
${listHtml(report.strengths)}

<h2>主要不足</h2>
${listHtml(report.weaknesses)}

<h2>单题复盘</h2>
${items}

<h2>改进计划</h2>
<h3>需要补充的知识点</h3>${listHtml(plan.knowledge_points)}
<h3>需要重新练习的题目</h3>${listHtml(plan.retry_questions)}
<h3>项目薄弱点</h3>${listHtml(plan.project_weaknesses)}
<h3>下一轮训练方向</h3>${listHtml(plan.next_training)}
<h3>可执行练习计划</h3>${listHtml(plan.weekly_plan)}

<footer>由 InterviewLab 本地生成 · ${new Date().toLocaleString('zh-CN')}</footer>
</body>
</html>`
}

export function downloadText(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], { type: `${mime};charset=utf-8` })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}
