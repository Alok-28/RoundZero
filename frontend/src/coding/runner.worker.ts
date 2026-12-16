/// <reference lib="webworker" />
import { PYTHON_HARNESS, pythonInputs, runJavaScript } from './harness'
import type { Language, Problem, RawCase } from './types'

type PyodideLike = {
  globals: { set: (name: string, value: unknown) => void }
  runPythonAsync: (code: string) => Promise<unknown>
  setStdout?: (options: { batched: (text: string) => void }) => void
}
export type WorkerRequestBody =
  | { type: 'load'; base: string }
  | { type: 'run'; language: Language; code: string; problem: Problem; indices: number[]; base: string }
export type WorkerRequest = WorkerRequestBody & { id: number }
export type WorkerResponse =
  | { id: number; type: 'loaded' }
  | { id: number; type: 'result'; cases: RawCase[]; stdout: string }
  | { id: number; type: 'error'; message: string }

let pyodide: Promise<PyodideLike> | null = null

function loadPython(base: string): Promise<PyodideLike> {
  pyodide ??= (async () => {
    // Served from our own origin (copied from the pyodide package at build time), not a CDN.
    const module = await import(/* @vite-ignore */ `${base}pyodide/${__PYODIDE_VERSION__}/pyodide.mjs`) as { loadPyodide: (options: { indexURL: string }) => Promise<PyodideLike> }
    return module.loadPyodide({ indexURL: `${base}pyodide/${__PYODIDE_VERSION__}/` })
  })()
  pyodide.catch(() => { pyodide = null })
  return pyodide
}

const scope = self as unknown as DedicatedWorkerGlobalScope
scope.onmessage = async (event: MessageEvent<WorkerRequest>) => {
  const request = event.data
  try {
    if (request.type === 'load') {
      await loadPython(request.base)
      scope.postMessage({ id: request.id, type: 'loaded' } satisfies WorkerResponse)
      return
    }
    if (request.language === 'javascript') {
      const { cases, stdout } = runJavaScript(request.code, request.problem, request.indices)
      scope.postMessage({ id: request.id, type: 'result', cases, stdout } satisfies WorkerResponse)
      return
    }
    const python = await loadPython(request.base)
    for (const [name, value] of Object.entries(pythonInputs(request.code, request.problem, request.indices))) python.globals.set(name, value)
    const raw = await python.runPythonAsync(PYTHON_HARNESS)
    const parsed = JSON.parse(String(raw)) as { cases: RawCase[]; stdout: string }
    scope.postMessage({ id: request.id, type: 'result', cases: parsed.cases, stdout: parsed.stdout } satisfies WorkerResponse)
  } catch (error) {
    scope.postMessage({ id: request.id, type: 'error', message: error instanceof Error ? error.message : String(error) } satisfies WorkerResponse)
  }
}
