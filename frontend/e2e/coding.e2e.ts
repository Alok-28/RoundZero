import { expect, test, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// Real browser, real Pyodide and Web Worker runners, real API and PostgreSQL. Only sign-in and the
// AI code reviewer are mocked (see backend/scripts/e2e/e2e_app.py).
const here = path.dirname(fileURLToPath(import.meta.url))
const bank = JSON.parse(readFileSync(path.join(here, '../../backend/app/coding/problems.json'), 'utf8')) as { title: string; function: string; tests: unknown[] }[]
const references = readFileSync(path.join(here, '../../backend/tests/coding_reference.py'), 'utf8')

/** The reference solution for one bank function, as standalone Python. */
function pythonSolution(name: string): string {
  const match = references.match(new RegExp(`^def ${name}\\([\\s\\S]*?(?=^def |^__all__)`, 'm'))
  if (!match) throw new Error(`No reference for ${name}`)
  return `import heapq\nfrom collections import Counter, defaultdict, deque\n\n${match[0].trimEnd()}\n`
}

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

async function replaceCode(page: Page, editorName: string, code: string) {
  const editor = page.getByRole('textbox', { name: editorName })
  await editor.click()
  await page.keyboard.press('ControlOrMeta+a')
  await page.keyboard.press('Delete')
  await page.keyboard.insertText(code)
}

test('candidate solves a coding problem in Python, hits a time limit, tries JavaScript and gets a report', async ({ page }) => {
  test.setTimeout(240_000)
  await signIn(page, randomUUID())
  await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Practice' }).click()
  await page.getByLabel('Target role').fill('Backend developer')
  await page.getByLabel('Mode').selectOption('coding')
  await page.getByLabel('Difficulty').selectOption('easy')
  await page.getByLabel('Target length').selectOption('1800')
  await page.getByRole('button', { name: 'Start interview' }).click()

  const heading = page.locator('#problem-title')
  await expect(heading).toBeVisible()
  await expect(page.getByText('Problem 1 of 2')).toBeVisible()
  const firstTitle = ((await heading.textContent()) ?? '').trim()
  const first = bank.find(item => item.title === firstTitle)
  expect(first, 'problem shown must come from the bank').toBeTruthy()

  // Python loads in the browser; an infinite loop is stopped by the worker time limit.
  await expect(page.getByRole('button', { name: /Run examples/ })).toBeEnabled({ timeout: 90_000 })
  await replaceCode(page, 'Python solution', `def ${first!.function}(*args):\n    while True:\n        pass\n`)
  await page.getByRole('button', { name: /Run examples/ }).click()
  await expect(page.getByText(/Time limit exceeded/)).toBeVisible({ timeout: 30_000 })

  await replaceCode(page, 'Python solution', pythonSolution(first!.function))
  await page.getByRole('button', { name: /Run examples/ }).click()
  await expect(page.getByText('2/2 examples passed')).toBeVisible({ timeout: 90_000 })
  await page.getByRole('textbox', { name: 'Your approach' }).fill('Walk the input once and keep what I need in a map.')
  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  const total = first!.tests.length
  await expect(page.getByText(`${total}/${total} tests passed`)).toBeVisible({ timeout: 30_000 })
  await page.getByRole('textbox', { name: 'Your answer about complexity' }).fill('Linear time, linear extra space.')
  await page.getByRole('button', { name: 'Submit and go to next problem' }).click()

  await expect(page.getByText('Problem 2 of 2')).toBeVisible()
  const secondTitle = ((await heading.textContent()) ?? '').trim()
  expect(secondTitle).not.toBe(first!.title)
  const second = bank.find(item => item.title === secondTitle)!
  await page.getByRole('combobox', { name: 'Language' }).selectOption('javascript')
  await replaceCode(page, 'JavaScript solution', `function ${second.function.replace(/_([a-z0-9])/g, (_m, c: string) => c.toUpperCase())}() {\n  console.log('not done yet')\n  return null\n}\n`)
  await page.getByRole('button', { name: 'Submit', exact: true }).click()
  await expect(page.getByText(`0/${second.tests.length} tests passed`)).toBeVisible()
  await page.getByRole('button', { name: 'Submit and finish' }).click()

  await expect(page.getByText('Session complete.', { exact: false })).toBeVisible()
  await expect(page.getByRole('heading', { name: `Problem 1: ${first!.title}` })).toBeVisible()
  await expect(page.getByText(`${total} of ${total} passed`, { exact: false }).first()).toBeVisible()
  await expect(page.getByText(`0 of ${second.tests.length} passed`, { exact: false }).first()).toBeVisible()
})
