import type { ArgKind, Language, Param, Problem, RawCase } from './types'

/** pair_to_target -> pairToTarget */
export const camel = (name: string) => name.replace(/_([a-z0-9])/g, (_match, char: string) => char.toUpperCase())
export const functionName = (problem: Problem, language: Language) => language === 'python' ? problem.function : camel(problem.function)
export const paramName = (param: Param, language: Language) => language === 'python' ? param.name : camel(param.name)

const usesTree = (problem: Problem) => [...problem.params, problem.returns].some(param => param.kind === 'tree')
const usesList = (problem: Problem) => [...problem.params, problem.returns].some(param => param.kind === 'linked_list' || param.kind === 'linked_lists')

export function starterCode(problem: Problem, language: Language): string {
  const names = problem.params.map(param => paramName(param, language))
  const signature = problem.params.map(param => `${paramName(param, language)}: ${param.type}`).join(', ')
  if (language === 'python') {
    const notes = [
      usesTree(problem) && '# TreeNode has .val, .left and .right',
      usesList(problem) && '# ListNode has .val and .next',
    ].filter(Boolean).join('\n')
    return `${notes ? notes + '\n\n' : ''}def ${problem.function}(${names.join(', ')}):\n    # ${signature} -> ${problem.returns.type}\n    pass\n`
  }
  const notes = [
    usesTree(problem) && '// TreeNode has .val, .left and .right',
    usesList(problem) && '// ListNode has .val and .next',
  ].filter(Boolean).join('\n')
  return `${notes ? notes + '\n\n' : ''}function ${functionName(problem, language)}(${names.join(', ')}) {\n  // ${signature} -> ${problem.returns.type}\n}\n`
}

const show = (value: unknown) => JSON.stringify(value)
export function describeArgs(problem: Problem, args: unknown[], language: Language = 'python'): string {
  return problem.params.map((param, index) => `${paramName(param, language)} = ${show(args[index])}`).join(', ')
}
export const describeValue = (value: unknown) => show(value)

// ---------------------------------------------------------------- JavaScript

export class TreeNode {
  val: unknown; left: TreeNode | null; right: TreeNode | null
  constructor(val: unknown = 0, left: TreeNode | null = null, right: TreeNode | null = null) { this.val = val; this.left = left; this.right = right }
}
export class ListNode {
  val: unknown; next: ListNode | null
  constructor(val: unknown = 0, next: ListNode | null = null) { this.val = val; this.next = next }
}

export function buildTree(values: unknown[]): TreeNode | null {
  if (!values.length || values[0] === null) return null
  const root = new TreeNode(values[0])
  const queue: TreeNode[] = [root]
  let index = 1
  while (queue.length && index < values.length) {
    const node = queue.shift() as TreeNode
    for (const side of ['left', 'right'] as const) {
      if (index < values.length && values[index] !== null) { node[side] = new TreeNode(values[index]); queue.push(node[side] as TreeNode) }
      index += 1
    }
  }
  return root
}

export function treeToList(root: unknown): unknown[] {
  const result: unknown[] = []
  const queue: unknown[] = [root]
  let guard = 0
  while (queue.length && guard++ < 200_000) {
    const node = queue.shift() as TreeNode | null | undefined
    if (!node) { result.push(null); continue }
    result.push(node.val)
    queue.push(node.left ?? null, node.right ?? null)
  }
  while (result.length && result[result.length - 1] === null) result.pop()
  return result
}

export function buildList(values: unknown[]): ListNode | null {
  const dummy = new ListNode(0)
  let tail = dummy
  for (const value of values) { tail.next = new ListNode(value); tail = tail.next }
  return dummy.next
}

export function listToValues(head: unknown, limit = 100_000): unknown[] {
  const values: unknown[] = []
  let node = head as ListNode | null | undefined
  while (node && values.length < limit) { values.push(node.val); node = node.next }
  return values
}

export function buildArg(value: unknown, kind: ArgKind): unknown {
  if (kind === 'tree') return buildTree(value as unknown[])
  if (kind === 'linked_list') return buildList(value as unknown[])
  if (kind === 'linked_lists') return (value as unknown[][]).map(buildList)
  return value
}

export function serialize(value: unknown, kind: ArgKind): unknown {
  if (kind === 'tree') return treeToList(value)
  if (kind === 'linked_list') return listToValues(value)
  if (value instanceof Set) return [...value]
  if (value === undefined) return null
  return JSON.parse(JSON.stringify(value) ?? 'null')
}

const format = (item: unknown) => typeof item === 'string' ? item : (() => { try { return JSON.stringify(item) } catch { return String(item) } })()

/** Run JavaScript tests synchronously. Call inside a worker: user code can loop forever. */
export function runJavaScript(code: string, problem: Problem, indices: number[]): { cases: RawCase[]; stdout: string } {
  const logs: string[] = []
  const fakeConsole = { log: (...items: unknown[]) => logs.push(items.map(format).join(' ')) }
  const sandboxConsole = { ...fakeConsole, info: fakeConsole.log, warn: fakeConsole.log, error: fakeConsole.log, debug: fakeConsole.log }
  const name = functionName(problem, 'javascript')
  let solve: ((...args: unknown[]) => unknown) | undefined
  let setupError: string | undefined
  try {
    const factory = new Function('TreeNode', 'ListNode', 'console', `"use strict";\n${code}\n;return typeof ${name} === "function" ? ${name} : undefined;`)
    solve = factory(TreeNode, ListNode, sandboxConsole) as typeof solve
    if (!solve) setupError = `Define a function named ${name}.`
  } catch (error) {
    setupError = error instanceof Error ? `${error.name}: ${error.message}` : String(error)
  }
  const cases: RawCase[] = indices.map(index => {
    if (setupError || !solve) return { index, error: setupError }
    const test = problem.tests[index]
    try {
      const args = test.args.map((arg, position) => buildArg(structuredClone(arg), problem.params[position].kind))
      return { index, actual: serialize(solve(...args), problem.returns.kind) }
    } catch (error) {
      return { index, error: error instanceof Error ? `${error.name}: ${error.message}` : String(error) }
    }
  })
  return { cases, stdout: logs.join('\n').slice(-4000) }
}

// ---------------------------------------------------------------- Python (runs in Pyodide)

/** Reads USER_CODE, TESTS_JSON and META_JSON from globals; evaluates to a JSON string. */
export const PYTHON_HARNESS = String.raw`
import copy, io, json, sys, traceback
from collections import deque

class TreeNode:
    def __init__(self, val=0, left=None, right=None):
        self.val, self.left, self.right = val, left, right
    def __repr__(self):
        return f"TreeNode({self.val!r})"

class ListNode:
    def __init__(self, val=0, next=None):
        self.val, self.next = val, next
    def __repr__(self):
        return f"ListNode({self.val!r})"

def _build_tree(values):
    if not values or values[0] is None:
        return None
    root = TreeNode(values[0]); queue = deque([root]); i = 1
    while queue and i < len(values):
        node = queue.popleft()
        for side in ("left", "right"):
            if i < len(values) and values[i] is not None:
                child = TreeNode(values[i]); setattr(node, side, child); queue.append(child)
            i += 1
    return root

def _tree_list(root):
    out = []; queue = deque([root]); guard = 0
    while queue and guard < 200000:
        guard += 1
        node = queue.popleft()
        if node is None:
            out.append(None); continue
        out.append(node.val); queue.extend((getattr(node, "left", None), getattr(node, "right", None)))
    while out and out[-1] is None:
        out.pop()
    return out

def _build_list(values):
    dummy = tail = ListNode(0)
    for v in values:
        tail.next = ListNode(v); tail = tail.next
    return dummy.next

def _list_values(head):
    out = []
    while head is not None and len(out) < 100000:
        out.append(head.val); head = head.next
    return out

def _build(value, kind):
    if kind == "tree": return _build_tree(value)
    if kind == "linked_list": return _build_list(value)
    if kind == "linked_lists": return [_build_list(v) for v in value]
    return value

def _plain(value, kind):
    if kind == "tree": return _tree_list(value)
    if kind == "linked_list": return _list_values(value)
    return value

def _default(value):
    if isinstance(value, (set, frozenset, tuple)):
        return list(value)
    return repr(value)

def _short_trace():
    lines = traceback.format_exc().strip().splitlines()
    keep = [line for line in lines if "solution.py" in line or not line.startswith("  File")]
    keep = [line for line in keep if not line.startswith("Traceback")]
    return "\n".join(keep[-4:])[:500]

def _run():
    meta = json.loads(META_JSON); tests = json.loads(TESTS_JSON)
    buffer = io.StringIO(); previous = sys.stdout; sys.stdout = buffer
    cases = []
    try:
        space = {"TreeNode": TreeNode, "ListNode": ListNode, "__name__": "__solution__"}
        setup_error = None
        try:
            exec(compile(USER_CODE, "solution.py", "exec"), space)
            solve = space.get(meta["function"])
            if not callable(solve):
                setup_error = "Define a function named " + meta["function"] + "."
        except BaseException:
            setup_error = _short_trace()
        for test in tests:
            if setup_error:
                cases.append({"index": test["index"], "error": setup_error}); continue
            try:
                args = [_build(copy.deepcopy(arg), kind) for arg, kind in zip(test["args"], meta["kinds"])]
                result = _plain(solve(*args), meta["returns"])
                cases.append({"index": test["index"], "actual": json.loads(json.dumps(result, default=_default))})
            except RecursionError:
                cases.append({"index": test["index"], "error": "RecursionError: maximum recursion depth exceeded"})
            except BaseException:
                cases.append({"index": test["index"], "error": _short_trace()})
    finally:
        sys.stdout = previous
    return json.dumps({"cases": cases, "stdout": buffer.getvalue()[-4000:]})

_run()
`

export function pythonInputs(code: string, problem: Problem, indices: number[]) {
  return {
    USER_CODE: code,
    TESTS_JSON: JSON.stringify(indices.map(index => ({ index, args: problem.tests[index].args }))),
    META_JSON: JSON.stringify({ function: problem.function, kinds: problem.params.map(param => param.kind), returns: problem.returns.kind }),
  }
}
