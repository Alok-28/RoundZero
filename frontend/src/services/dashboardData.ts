import type { SkillPoint, TrendPoint, WeekPoint } from '../components/DashboardCharts'

type History = { session_id: string; score: number; sample_count: number; created_at: string }
type Skill = { skill: string; average_score: number; sample_count: number; history?: History[] }

const shortDate = (value: Date) => value.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

/** One point per scored session: the answer-weighted average across that session's skills. */
export function sessionTrend(skills: Skill[]): TrendPoint[] {
  const sessions = new Map<string, { total: number; answers: number; at: number }>()
  for (const skill of skills) {
    for (const point of skill.history ?? []) {
      const entry = sessions.get(point.session_id) ?? { total: 0, answers: 0, at: Date.parse(point.created_at) }
      entry.total += point.score * point.sample_count
      entry.answers += point.sample_count
      entry.at = Math.min(entry.at, Date.parse(point.created_at))
      sessions.set(point.session_id, entry)
    }
  }
  return [...sessions.values()]
    .filter(entry => entry.answers > 0)
    .sort((a, b) => a.at - b.at)
    .map(entry => ({ label: shortDate(new Date(entry.at)), score: Math.round((entry.total / entry.answers) * 10) / 10, answers: entry.answers }))
}

export function skillBars(skills: Skill[]): SkillPoint[] {
  return [...skills]
    .sort((a, b) => b.average_score - a.average_score)
    .slice(0, 8)
    .map(skill => ({ skill: skill.skill, score: Math.round(skill.average_score * 10) / 10, answers: skill.sample_count }))
}

/** Sessions started per week (weeks start Monday) for the last `weeks` weeks, oldest first. */
export function weeklyActivity(createdAt: string[], weeks = 8, now = new Date()): WeekPoint[] {
  const start = new Date(now)
  start.setHours(0, 0, 0, 0)
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7) - (weeks - 1) * 7)
  const buckets = Array.from({ length: weeks }, (_, i) => {
    const day = new Date(start); day.setDate(start.getDate() + i * 7)
    return { from: day.getTime(), week: shortDate(day), sessions: 0 }
  })
  const weekMs = 7 * 24 * 60 * 60 * 1000
  for (const value of createdAt) {
    const index = Math.floor((Date.parse(value) - start.getTime()) / weekMs)
    if (index >= 0 && index < weeks) buckets[index].sessions += 1
  }
  return buckets.map(({ week, sessions }) => ({ week, sessions }))
}
