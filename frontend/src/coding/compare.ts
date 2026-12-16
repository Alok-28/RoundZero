import type { Compare } from './types'

/** Stable JSON with sorted object keys, used as a sort key. */
export function stableKey(value: unknown): string {
  return JSON.stringify(value, (_key, item: unknown) => {
    if (item && typeof item === 'object' && !Array.isArray(item)) {
      return Object.fromEntries(Object.entries(item as Record<string, unknown>).sort(([a], [b]) => a.localeCompare(b)))
    }
    return item
  }) ?? 'undefined'
}

export function deepEqual(a: unknown, b: unknown): boolean {
  if (typeof a === 'boolean' || typeof b === 'boolean') return a === b
  if (Array.isArray(a) || Array.isArray(b)) {
    return Array.isArray(a) && Array.isArray(b) && a.length === b.length && a.every((item, index) => deepEqual(item, b[index]))
  }
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    const keysA = Object.keys(a as object), keysB = Object.keys(b as object)
    return keysA.length === keysB.length && keysA.every(key => deepEqual((a as Record<string, unknown>)[key], (b as Record<string, unknown>)[key]))
  }
  return a === b
}

const sortRows = (rows: unknown[]) => [...rows].sort((x, y) => stableKey(x).localeCompare(stableKey(y)))

/** Same rules as backend/app/coding/structures.py `matches`. */
export function matches(actual: unknown, expected: unknown, compare: Compare): boolean {
  if (compare === 'float') {
    return typeof actual === 'number' && typeof expected === 'number' && Math.abs(actual - expected) <= 1e-6
  }
  if (compare === 'sorted') {
    return Array.isArray(actual) && Array.isArray(expected) && deepEqual(sortRows(actual), sortRows(expected))
  }
  if (compare === 'sorted_nested') {
    if (!Array.isArray(actual) || !Array.isArray(expected) || !actual.every(Array.isArray)) return false
    const normalize = (rows: unknown[]) => sortRows((rows as unknown[][]).map(row => sortRows(row)))
    return deepEqual(normalize(actual), normalize(expected as unknown[]))
  }
  return deepEqual(actual, expected)
}
