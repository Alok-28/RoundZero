export type Language = 'python' | 'javascript'
export type ArgKind = 'value' | 'tree' | 'linked_list' | 'linked_lists'
export type Compare = 'exact' | 'sorted' | 'sorted_nested' | 'float'

export type Param = { name: string; type: string; kind: ArgKind }
export type CodingTest = { args: unknown[]; expected: unknown; hidden: boolean }
export type Problem = {
  id: string
  title: string
  topic: string
  difficulty: 'easy' | 'medium' | 'hard'
  function: string
  params: Param[]
  returns: Param
  compare: Compare
  tags: string[]
  statement: string
  constraints: string[]
  hints: string[]
  complexity: { time: string; space: string }
  tests: CodingTest[]
}

/** What a runner reports for one test before comparison. */
export type RawCase = { index: number; actual?: unknown; error?: string }
export type CaseResult = { index: number; passed: boolean; actual?: unknown; error?: string; hidden: boolean }
export type RunOutcome = { cases: CaseResult[]; stdout: string; passed: number; total: number; fatal?: string }
