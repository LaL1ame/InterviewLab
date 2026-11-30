/**
 * Browser E2E: settings → create interview → start → follow-ups → pause/resume
 * → completion → report → dashboard → history filters.
 *
 * Prerequisites (see README):
 *   - backend on http://127.0.0.1:8000 (serving frontend/dist)
 *   - mock LLM on http://127.0.0.1:8010 (scripts/mock_llm.py)
 * Run: node scripts/e2e.mjs
 */
import { createRequire } from 'node:module'
import { mkdirSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const { chromium } = require('../frontend/node_modules/playwright-core')

const BASE = process.env.BASE_URL || 'http://127.0.0.1:8000'
const MOCK = process.env.MOCK_LLM_URL || 'http://127.0.0.1:8010/v1'
const CHROME = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const HERE = dirname(fileURLToPath(import.meta.url))
const SHOTS = resolve(HERE, '../docs/screenshots')
mkdirSync(SHOTS, { recursive: true })

const consoleErrors = []
let browser

function log(step) {
  console.log(`\n▶ ${step}`)
}

async function shot(page, name, fullPage = false) {
  await page.screenshot({ path: resolve(SHOTS, `${name}.png`), fullPage })
}

async function waitIdle(page) {
  await page.waitForFunction(() => !document.querySelector('.chat-status.busy'), null, {
    timeout: 90_000,
  })
}

try {
  browser = await chromium.launch({
    executablePath: CHROME,
    headless: true,
    args: ['--disable-dev-shm-usage'],
  })
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  page.on('console', (message) => {
    if (message.type() !== 'error') return
    const text = message.text()
    if (/favicon|Failed to load resource.*404/i.test(text)) return
    consoleErrors.push(text)
  })
  page.on('pageerror', (error) => consoleErrors.push(`pageerror: ${error}`))

  log('Settings: configure mock LLM and test connection')
  await page.goto(`${BASE}/settings`, { waitUntil: 'networkidle' })
  await page.getByRole('heading', { name: '设置' }).waitFor()
  await page.locator('input[placeholder="https://api.deepseek.com"]').fill(MOCK)
  await page.locator('input[placeholder="deepseek-chat"]').fill('mock-model')
  await page.getByRole('button', { name: '保存配置' }).click()
  await page.getByText('LLM 配置已保存').waitFor({ timeout: 15_000 })
  await page.getByRole('button', { name: '测试连接' }).click()
  await page.getByText('连接成功', { exact: false }).first().waitFor({ timeout: 20_000 })
  await shot(page, 'settings')

  log('Dashboard empty state')
  await page.goto(`${BASE}/dashboard`, { waitUntil: 'networkidle' })
  await page.getByRole('heading', { name: '工作台' }).waitFor()
  await shot(page, 'dashboard')

  log('Create interview with resume upload')
  await page.getByRole('button', { name: '新建面试' }).first().click()
  await page.waitForURL('**/interviews/new')
  await page.setInputFiles('input[type="file"]', {
    name: 'e2e-resume.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from(
      '张端,AI 应用开发工程师,3 年 RAG 与 Agent 系统开发经验,负责过检索链路优化与在线推理服务。\n' +
        '熟悉 Python、FastAPI、向量数据库与流式接口设计,主导过一次检索延迟下降 40% 的项目。\n',
      'utf-8',
    ),
  })
  await page.getByText('查看解析内容').waitFor({ timeout: 20_000 })
  await page.locator('input[placeholder="你的姓名"]').fill('端到端测试')
  await page.locator('input[placeholder="例如:Python 后端工程师"]').fill('AI 应用开发工程师')
  await page.locator('input[placeholder="例如:字节跳动"]').fill('InterviewLab Lab')
  await page.locator('.option-card').filter({ hasText: '专项面试' }).click()
  await page.locator('.scope-chip').filter({ hasText: /^AI 大模型应用$/ }).click()
  await page.locator('.scope-chip').filter({ hasText: /^RAG$/ }).click()
  await page.locator('.segmented button').filter({ hasText: /^5$/ }).click()
  await shot(page, 'create-interview', true)

  log('Generate interview plan')
  await page.getByRole('button', { name: '生成面试计划并开始' }).click()
  await page.waitForURL(/\/interviews\/\d+$/, { timeout: 90_000 })
  await page.locator('.bubble').first().waitFor({ timeout: 60_000 })
  await waitIdle(page)
  await shot(page, 'interview')

  log('Pause and resume')
  await page.locator('.topbar-right').getByRole('button', { name: '暂停面试' }).click()
  await page.getByText('面试已暂停,当前题目与进度已保存。').waitFor({ timeout: 10_000 })
  await shot(page, 'interview-paused')
  await page.locator('.topbar-right').getByRole('button', { name: '恢复面试' }).click()
  await page.waitForFunction(
    () => document.querySelector('.chat-status')?.textContent?.includes('面试进行中'),
    null,
    { timeout: 10_000 },
  )

  log('Answer questions until the interview completes')
  let turns = 0
  for (; turns < 20; turns += 1) {
    const ended = await page.locator('.banner-stack .el-alert--success').count()
    if (ended) break
    const textarea = page.locator('.composer textarea')
    await textarea.waitFor({ state: 'visible' })
    if (await textarea.isDisabled()) {
      await page.waitForTimeout(500)
      continue
    }
    await textarea.fill(
      '我会把 I/O 密集与 CPU 密集任务拆分,使用 asyncio 与线程池组合,并通过压测与监控数据验证稳定性,同时准备降级方案。',
    )
    await page.locator('.send-tools button').filter({ hasText: '发送' }).click()
    await page.waitForSelector('.chat-status.busy', { timeout: 15_000 }).catch(() => {})
    await waitIdle(page)
    await page.waitForTimeout(150)
    if (turns === 0) await shot(page, 'interview-followup')
  }
  await page.locator('.banner-stack .el-alert--success').waitFor({ timeout: 30_000 })
  console.log(`   answered turns: ${turns}`)

  log('Generate report')
  await page.locator('.topbar-right').getByRole('button', { name: '生成报告' }).click()
  await page
    .locator('.el-message-box__btns button')
    .filter({ hasText: '生成报告' })
    .click()
  await page.waitForURL(/\/interviews\/\d+\/report$/, { timeout: 120_000 })
  await page.getByText('单题复盘').waitFor({ timeout: 30_000 })
  const score = (await page.locator('.score-ring strong').innerText()).trim()
  if (score !== '82') throw new Error(`unexpected score: ${score}`)
  await shot(page, 'report')
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
  await page.waitForTimeout(300)
  await shot(page, 'report-bottom')
  await page.evaluate(() => window.scrollTo(0, 0))

  log('Export report as HTML and Markdown')
  const [htmlDownload] = await Promise.all([
    page.waitForEvent('download', { timeout: 15_000 }),
    page.getByRole('button', { name: 'HTML', exact: true }).click(),
  ])
  if (!htmlDownload.suggestedFilename().endsWith('.html')) {
    throw new Error(`unexpected HTML filename: ${htmlDownload.suggestedFilename()}`)
  }
  const [mdDownload] = await Promise.all([
    page.waitForEvent('download', { timeout: 15_000 }),
    page.getByRole('button', { name: 'Markdown', exact: true }).click(),
  ])
  if (!mdDownload.suggestedFilename().endsWith('.md')) {
    throw new Error(`unexpected Markdown filename: ${mdDownload.suggestedFilename()}`)
  }

  log('Dashboard reflects the real record')
  await page.goto(`${BASE}/dashboard`, { waitUntil: 'networkidle' })
  await page.getByText('最近面试').first().waitFor()
  const total = (await page.locator('.stat-card').first().locator('.stat-value').innerText()).trim()
  if (total !== '1') throw new Error(`dashboard total should be 1, got ${total}`)
  await shot(page, 'dashboard-filled')

  log('History filters')
  await page.goto(`${BASE}/history`, { waitUntil: 'networkidle' })
  await page.getByText('AI 应用开发工程师').first().waitFor()
  await shot(page, 'history')
  const jobFilter = page.locator('input[placeholder="按岗位筛选"]')
  await jobFilter.fill('AI 应用')
  await page.getByRole('button', { name: '筛选' }).click()
  await page.waitForTimeout(400)
  if ((await page.locator('.el-table__row').count()) < 1) {
    throw new Error('history filter returned no rows')
  }
  await jobFilter.fill('完全不存在的岗位')
  await page.getByRole('button', { name: '筛选' }).click()
  await page.getByText('没有匹配的面试记录').waitFor({ timeout: 10_000 })
  await page.getByRole('button', { name: '清除筛选' }).click()
  await page.waitForTimeout(400)
  const rows = await page.locator('.el-table__row').count()
  if (rows < 1) throw new Error('reset filter did not restore rows')

  log('Delete the record from history')
  await page.locator('.el-table__row').first().getByRole('button', { name: '删除' }).click()
  await page.locator('.el-message-box__btns button').filter({ hasText: '删除' }).click()
  await page.getByText('还没有面试记录').waitFor({ timeout: 15_000 })
  if ((await page.locator('.el-table__row').count()) !== 0) {
    throw new Error('record still present after deletion')
  }

  if (consoleErrors.length) {
    console.log('\nConsole errors:')
    consoleErrors.forEach((error) => console.log(`  - ${error}`))
    throw new Error(`${consoleErrors.length} console error(s) detected`)
  }

  console.log('\n✅ E2E passed — screenshots in docs/screenshots/')
} catch (error) {
  console.error('\n❌ E2E failed:', error)
  if (browser) {
    const pages = browser.contexts().flatMap((context) => context.pages())
    if (pages[0]) {
      await pages[0]
        .screenshot({ path: resolve(SHOTS, 'e2e-failure.png'), fullPage: true })
        .catch(() => {})
    }
  }
  process.exitCode = 1
} finally {
  await browser?.close()
}
