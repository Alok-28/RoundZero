import { expect, test, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// Models and Supabase are mocked (see backend/scripts/e2e/e2e_app.py); everything else is real:
// React UI, routing, FastAPI, ownership checks, PostgreSQL persistence, reports and PDF export.
const fixture = path.join(path.dirname(fileURLToPath(import.meta.url)), 'fixtures', 'sample-resume.pdf')

const nav = (page: Page) => page.getByRole('navigation', { name: 'Primary' })

async function signIn(page: Page, userId: string) {
  await page.route('http://supabase.e2e.test/**', route => route.fulfill({
    status: 200, contentType: 'application/json', body: JSON.stringify({ access_token: `e2e-${userId}` }),
  }))
  await page.goto('/login')
  await page.getByRole('textbox', { name: 'Email' }).fill('asha@example.test')
  await page.getByLabel('Password').fill('test-password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('navigation', { name: 'Primary' })).toBeVisible()
}

test('candidate prepares context, practises, gets a report, tracks progress and deletes data', async ({ page, browser }) => {
  const userId = randomUUID()
  await signIn(page, userId)

  // Empty dashboard: no invented numbers.
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Welcome back.')
  await expect(page.getByText('No scored answers yet')).toBeVisible()

  // Profile.
  await nav(page).getByRole('link', { name: 'Settings' }).click()
  await page.getByLabel('Display name').fill('Asha')
  await page.getByLabel('Target role').fill('Backend developer')
  await page.getByRole('button', { name: 'Save profile' }).click()
  await expect(page.getByText('Profile saved.')).toBeVisible()

  // Resume upload, extracted context review and correction, job description.
  await nav(page).getByRole('link', { name: 'Resume & job' }).click()
  await page.getByLabel('Resume PDF').setInputFiles(fixture)
  await expect(page.getByText(/Review the extracted context/)).toBeVisible()
  const skills = page.getByLabel('Skills, separated by commas')
  await expect(skills).toHaveValue(/postgresql/i)
  await skills.fill(`${await skills.inputValue()}, redis`)
  await page.getByRole('button', { name: 'Save corrections' }).click()
  await expect(page.getByText('Resume context saved.')).toBeVisible()
  await page.getByLabel('Job title').fill('Backend Engineer')
  await page.getByLabel(/Description/).fill('Build reliable Python APIs on PostgreSQL with strong query performance.')
  await page.getByRole('button', { name: 'Save job' }).click()
  await expect(page.getByText('Job description saved.')).toBeVisible()

  // Personalised interview with typed answers.
  await nav(page).getByRole('link', { name: 'Practice' }).click()
  await expect(page.getByLabel('Target role')).toHaveValue('Backend developer')
  await page.getByLabel('Resume context').selectOption({ label: 'sample-resume.pdf' })
  await page.getByLabel('Job description').selectOption({ label: 'Backend Engineer' })
  await page.getByRole('button', { name: 'Start interview' }).click()
  await expect(page.getByRole('region', { name: 'Current question' }).getByText(/How would you find why a query became slow/)).toBeVisible()
  await expect(page).toHaveURL(/\/interviews\/[0-9a-f-]{36}$/)
  const interviewUrl = page.url()

  const answer = page.getByLabel('Your answer or corrected transcript')
  await answer.fill('I would run EXPLAIN ANALYZE and look for a sequential scan.')
  await page.getByRole('button', { name: 'Submit answer' }).click()
  await expect(page.getByRole('region', { name: 'Current question' }).getByText(/Which index would you add/)).toBeVisible()

  // Recovery: a full reload restores the session from the database.
  await page.reload()
  await expect(page.getByRole('region', { name: 'Current question' }).getByText(/Which index would you add/)).toBeVisible()
  await expect(page.getByText('1 answered so far')).toBeVisible()

  await answer.fill('A composite index on customer_id and created_at, accepting slower writes.')
  await page.getByRole('button', { name: 'Submit answer' }).click()
  await expect(page.getByRole('region', { name: 'Current question' }).getByText(/How would you prove the change helped/)).toBeVisible()
  await page.getByRole('button', { name: 'Finish interview' }).click()

  // Report with evidence and PDF export.
  await expect(page.getByText('Session complete.', { exact: false })).toBeVisible()
  await expect(page.getByText('76.7 / 100').first()).toBeVisible()
  await expect(page.getByText(/Evidence from your answer/).first()).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download PDF' }).click()
  expect((await download).suggestedFilename()).toBe('dryrun-report.pdf')

  // Progress and dashboard reflect the scored answers.
  await nav(page).getByRole('link', { name: 'Progress & coach' }).click()
  await expect(page.getByText(/SQL: 76\.7 \/ 100/)).toBeVisible()
  await nav(page).getByRole('link', { name: 'Dashboard' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Welcome back, Asha.')
  await expect(page.locator('.stat', { hasText: 'Coaching average' })).toContainText('76.7')

  // Another user cannot open this interview.
  const other = await browser.newPage()
  await signIn(other, randomUUID())
  await other.goto(interviewUrl)
  await expect(other.getByRole('alert')).toContainText(/not found/i)
  await other.close()

  // Deletion removes the interview, its report and progress.
  await page.goto(interviewUrl)
  page.once('dialog', dialog => void dialog.accept())
  await page.getByRole('button', { name: 'Delete this interview and report' }).click()
  await expect(page).toHaveURL(/\/interviews\/new$/)
  await expect(page.getByText('No interviews yet.')).toBeVisible()
  await nav(page).getByRole('link', { name: 'Progress & coach' }).click()
  await expect(page.getByText(/No scored answers yet/)).toBeVisible()
})
