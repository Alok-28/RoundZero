import { matches } from './compare'
import type { Language, Problem, RawCase, RunOutcome } from './types'
import type { WorkerRequest, WorkerRequestBody, WorkerResponse } from './runner.worker'

/** Time allowed for the code itself, after Python has loaded. */
export const TIME_LIMIT_MS: Record<Language, number> = { python: 10_000, javascript: 5_000 }
const LOAD_LIMIT_MS = 90_000

type Pending = { resolve: (value: WorkerResponse) => void; timer: number }

/**
 * Runs candidate code in a dedicated Web Worker. A run that exceeds its time limit (an infinite
 * loop, say) is stopped by terminating the worker; the next run starts a fresh one.
 */
export class CodeRunner {
  private worker: Worker | null = null
  private pending = new Map<number, Pending>()
  private nextId = 1
  private pythonReady = false
  private readonly base: string

  constructor(base = `${self.location.origin}${import.meta.env.BASE_URL}`) { this.base = base }

  private ensureWorker(): Worker {
    if (this.worker) return this.worker
    const worker = new Worker(new URL('./runner.worker.ts', import.meta.url), { type: 'module' })
    worker.onmessage = (event: MessageEvent<WorkerResponse>) => {
      const entry = this.pending.get(event.data.id)
      if (!entry) return
      window.clearTimeout(entry.timer)
      this.pending.delete(event.data.id)
      entry.resolve(event.data)
    }
    worker.onerror = event => { event.preventDefault(); this.reset('The code runner stopped unexpectedly.') }
    this.worker = worker
    return worker
  }

  private reset(message: string) {
    this.worker?.terminate()
    this.worker = null
    this.pythonReady = false
    for (const [id, entry] of this.pending) { window.clearTimeout(entry.timer); entry.resolve({ id, type: 'error', message }) }
    this.pending.clear()
  }

  private send(request: WorkerRequestBody, limit: number, timeoutMessage: string): Promise<WorkerResponse> {
    const worker = this.ensureWorker()
    const id = this.nextId++
    return new Promise(resolve => {
      const timer = window.setTimeout(() => this.reset(timeoutMessage), limit)
      this.pending.set(id, { resolve, timer })
      worker.postMessage({ ...request, id } as WorkerRequest)
    })
  }

  get isPythonReady() { return this.pythonReady }

  async loadPython(): Promise<string | null> {
    if (this.pythonReady) return null
    const response = await this.send({ type: 'load', base: this.base }, LOAD_LIMIT_MS, 'Python took too long to load. Check your connection and try again.')
    if (response.type === 'error') return response.message
    this.pythonReady = true
    return null
  }

  async run(language: Language, code: string, problem: Problem, indices: number[]): Promise<RunOutcome> {
    if (language === 'python') {
      const failed = await this.loadPython()
      if (failed) return failure(problem, indices, failed)
    }
    const seconds = TIME_LIMIT_MS[language] / 1000
    const response = await this.send(
      { type: 'run', language, code, problem, indices, base: this.base },
      TIME_LIMIT_MS[language],
      `Time limit exceeded: the code ran for more than ${seconds} seconds. Look for an infinite loop or a slower-than-needed approach.`,
    )
    if (response.type !== 'result') return failure(problem, indices, response.type === 'error' ? response.message : 'Unexpected runner response')
    return grade(problem, response.cases, response.stdout)
  }

  dispose() { this.reset('Runner closed') }
}

export function grade(problem: Problem, raw: RawCase[], stdout: string): RunOutcome {
  const cases = raw.map(item => {
    const test = problem.tests[item.index]
    const passed = item.error === undefined && matches(item.actual, test.expected, problem.compare)
    return { index: item.index, passed, actual: item.actual, error: item.error, hidden: test.hidden }
  })
  return { cases, stdout, passed: cases.filter(item => item.passed).length, total: cases.length }
}

function failure(problem: Problem, indices: number[], message: string): RunOutcome {
  return { cases: indices.map(index => ({ index, passed: false, error: message, hidden: problem.tests[index].hidden })), stdout: '', passed: 0, total: indices.length, fatal: message }
}
