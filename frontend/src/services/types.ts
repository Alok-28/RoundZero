export type Profile = { id: string; display_name: string | null; target_role: string | null }
export type InterviewSummary = { id: string; role: string; mode: string; difficulty: string; status: string; created_at: string; turns: { id: string }[] }
export type Progress = { overall_average: number | null; assessed_answers: number; skills: { skill: string; average_score: number; sample_count: number }[]; recurring_gaps: { concept: string; session_count: number }[] }
export type Plan = { status: 'empty' | 'ready'; assessed_answers: number; recommendation: string; tasks: { skill: string; concept: string; action: string }[] }
