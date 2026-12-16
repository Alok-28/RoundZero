import { describe, expect, it } from 'vitest'
import bank from '../../../backend/app/coding/problems.json'
import { matches } from '../coding/compare'
import { buildTree, camel, runJavaScript, starterCode, treeToList } from '../coding/harness'
import { grade } from '../coding/runner'
import type { Problem } from '../coding/types'

const problems = bank as unknown as Problem[]
const problem = (id: string) => problems.find(item => item.id === id) as Problem
const everyTest = (item: Problem) => item.tests.map((_test, index) => index)

function solve(id: string, code: string) {
  const item = problem(id)
  const { cases, stdout } = runJavaScript(code, item, everyTest(item))
  return { outcome: grade(item, cases, stdout), item }
}

// JavaScript reference solutions covering each argument kind and comparison rule in the bank.
const SOLUTIONS: Record<string, string> = {
  'pair-to-target': `function pairToTarget(nums, target) { const seen = new Map(); for (let i = 0; i < nums.length; i++) { if (seen.has(target - nums[i])) return [seen.get(target - nums[i]), i]; seen.set(nums[i], i) } return [] }`,
  'balanced-brackets': `function balancedBrackets(s) { const pairs = { ')': '(', ']': '[', '}': '{' }; const stack = []; for (const c of s) { if (c in pairs) { if (stack.pop() !== pairs[c]) return false } else stack.push(c) } return stack.length === 0 }`,
  'reverse-list': `function reverseList(head) { let prev = null; while (head) { const next = head.next; head.next = prev; prev = head; head = next } return prev }`,
  'invert-tree': `function invertTree(root) { if (root) { [root.left, root.right] = [invertTree(root.right), invertTree(root.left)] } return root }`,
  'level-order': `function levelOrder(root) { if (!root) return []; const out = []; let level = [root]; while (level.length) { out.push(level.map(n => n.val)); level = level.flatMap(n => [n.left, n.right].filter(Boolean)) } return out }`,
  'group-anagrams': `function groupAnagrams(words) { const groups = new Map(); for (const w of words) { const k = [...w].sort().join(''); groups.set(k, [...(groups.get(k) ?? []), w]) } return [...groups.values()] }`,
  'most-frequent': `function mostFrequent(nums, k) { const c = new Map(); nums.forEach(n => c.set(n, (c.get(n) ?? 0) + 1)); return [...c.entries()].sort((a, b) => b[1] - a[1]).slice(0, k).map(e => e[0]) }`,
  'median-of-two': `function medianOfTwo(first, second) { const m = [...first, ...second].sort((a, b) => a - b); const n = m.length; return n % 2 ? m[(n - 1) / 2] : (m[n / 2 - 1] + m[n / 2]) / 2 }`,
  'merge-k-lists': `function mergeKLists(lists) { const values = []; for (let node of lists) { while (node) { values.push(node.val); node = node.next } } values.sort((a, b) => a - b); let head = null; for (let i = values.length - 1; i >= 0; i--) head = new ListNode(values[i], head); return head }`,
  'is-search-tree': `function isSearchTree(root) { const ok = (n, lo, hi) => !n || (n.val > lo && n.val < hi && ok(n.left, lo, n.val) && ok(n.right, n.val, hi)); return ok(root, -Infinity, Infinity) }`,
}

describe('JavaScript harness against the problem bank', () => {
  it.each(Object.entries(SOLUTIONS))('%s passes every test with a correct solution', (id, code) => {
    const { outcome, item } = solve(id, code)
    expect(outcome.cases.filter(item => !item.passed)).toEqual([])
    expect(outcome.passed).toBe(item.tests.length)
  })

  it('reports wrong answers, runtime errors, missing functions and syntax errors per test', () => {
    const wrong = solve('pair-to-target', 'function pairToTarget(nums, target) { return [1, 0] }').outcome
    expect(wrong.passed).toBeLessThan(wrong.total)
    expect(wrong.cases[0]).toMatchObject({ passed: false, actual: [1, 0] })
    const crash = solve('pair-to-target', 'function pairToTarget(nums) { return nums.missing.length }').outcome
    expect(crash.cases[0].error).toMatch(/TypeError/)
    const absent = solve('pair-to-target', 'function somethingElse() {}').outcome
    expect(absent.cases[0].error).toBe('Define a function named pairToTarget.')
    const syntax = solve('pair-to-target', 'function pairToTarget( {').outcome
    expect(syntax.cases.every(item => item.error?.startsWith('SyntaxError'))).toBe(true)
  })

  it('captures console output and returns undefined as null', () => {
    const { outcome } = solve('pair-to-target', 'function pairToTarget(nums) { console.log("checking", nums.length) }')
    expect(outcome.stdout).toContain('checking 4')
    expect(outcome.cases[0].actual).toBeNull()
  })

  it('does not let one test mutate the inputs of another', () => {
    const { outcome } = solve('pair-to-target', `${SOLUTIONS['pair-to-target'].replace('{ const seen', '{ nums.reverse(); nums.reverse(); const seen')}`)
    expect(outcome.passed).toBe(outcome.total)
  })
})

describe('bank shape and comparison rules', () => {
  it('has examples, hidden tests and three hints for every problem', () => {
    expect(problems.length).toBeGreaterThanOrEqual(30)
    for (const item of problems) {
      expect(item.tests.slice(0, 2).every(test => !test.hidden)).toBe(true)
      expect(item.tests.some(test => test.hidden)).toBe(true)
      expect(item.hints).toHaveLength(3)
    }
  })

  it('compares like the backend', () => {
    expect(matches([[1, 2], [3]], [[3], [2, 1]], 'sorted_nested')).toBe(true)
    expect(matches([3, 1], [1, 3], 'sorted')).toBe(true)
    expect(matches([1, 3], [3, 1], 'exact')).toBe(false)
    expect(matches(2.5000001, 2.5, 'float')).toBe(true)
    expect(matches(1, true, 'exact')).toBe(false)
    expect(treeToList(buildTree([1, null, 2, 3]))).toEqual([1, null, 2, 3])
  })

  it('writes starter code with the right names for each language', () => {
    const item = problem('pair-to-target')
    expect(starterCode(item, 'python')).toContain('def pair_to_target(nums, target):')
    expect(starterCode(item, 'javascript')).toContain('function pairToTarget(nums, target) {')
    expect(starterCode(problem('tree-depth'), 'python')).toContain('TreeNode has .val')
    expect(camel('word_ladder_steps')).toBe('wordLadderSteps')
  })
})
