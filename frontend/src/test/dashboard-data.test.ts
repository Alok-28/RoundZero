import { describe, expect, it } from 'vitest'
import { sessionTrend, skillBars, weeklyActivity } from '../services/dashboardData'

describe('dashboard chart data', () => {
  it('builds one answer-weighted point per scored session, oldest first', () => {
    const trend = sessionTrend([
      { skill: 'SQL', average_score: 70, sample_count: 3, history: [
        { session_id: 'b', score: 80, sample_count: 1, created_at: '2026-12-10T10:00:00Z' },
        { session_id: 'a', score: 60, sample_count: 2, created_at: '2026-12-01T10:00:00Z' },
      ] },
      { skill: 'Python', average_score: 90, sample_count: 1, history: [
        { session_id: 'b', score: 90, sample_count: 3, created_at: '2026-12-10T10:00:00Z' },
      ] },
    ])
    expect(trend.map(point => point.score)).toEqual([60, 87.5])
    expect(trend.map(point => point.answers)).toEqual([2, 4])
  })

  it('returns no points when nothing has been scored', () => {
    expect(sessionTrend([])).toEqual([])
    expect(skillBars([])).toEqual([])
  })

  it('counts sessions into Monday-based weeks and ignores older ones', () => {
    const now = new Date(2026, 11, 16, 12) // Wednesday 16 Dec 2026
    const weeks = weeklyActivity([
      new Date(2026, 11, 14, 9).toISOString(), // Monday this week
      new Date(2026, 11, 16, 9).toISOString(), // today
      new Date(2026, 11, 8, 9).toISOString(), // last week
      new Date(2026, 8, 1, 9).toISOString(), // too old
    ], 8, now)
    expect(weeks).toHaveLength(8)
    expect(weeks[7].sessions).toBe(2)
    expect(weeks[6].sessions).toBe(1)
    expect(weeks.reduce((sum, week) => sum + week.sessions, 0)).toBe(3)
  })
})
