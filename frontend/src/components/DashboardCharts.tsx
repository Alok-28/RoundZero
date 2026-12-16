import { Bar, BarChart, CartesianGrid, LabelList, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export type TrendPoint = { label: string; score: number; answers: number }
export type SkillPoint = { skill: string; score: number; answers: number }
export type WeekPoint = { week: string; sessions: number }

type Props =
  | { kind: 'trend'; data: TrendPoint[] }
  | { kind: 'skills'; data: SkillPoint[] }
  | { kind: 'activity'; data: WeekPoint[] }

const tooltipStyle = {
  background: 'var(--surface)', border: '1px solid var(--border-strong)', borderRadius: 10,
  color: 'var(--text)', fontSize: 14, boxShadow: 'var(--shadow)',
}
const axis = { tickLine: false, axisLine: false, tick: { fontSize: 13 } }

/** Charts are colored by CSS (see .chart rules), so they follow the light/dark theme. */
export default function DashboardCharts(props: Props) {
  if (props.kind === 'trend') {
    return <div className="chart chart-trend" aria-hidden="true"><ResponsiveContainer width="100%" height={230}>
      <LineChart accessibilityLayer={false} data={props.data} margin={{ top: 12, right: 16, bottom: 0, left: -18 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="label" {...axis} />
        <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} {...axis} />
        <Tooltip contentStyle={tooltipStyle} formatter={(value) => [`${Number(value).toFixed(1)} / 100`, 'Session score']} />
        <Line type="monotone" dataKey="score" strokeWidth={3} dot={{ r: 5, strokeWidth: 2 }} activeDot={{ r: 7 }} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer></div>
  }
  if (props.kind === 'skills') {
    const height = Math.max(120, props.data.length * 46)
    return <div className="chart chart-skills" aria-hidden="true"><ResponsiveContainer width="100%" height={height}>
      <BarChart accessibilityLayer={false} data={props.data} layout="vertical" margin={{ top: 4, right: 48, bottom: 4, left: 0 }}>
        <XAxis type="number" domain={[0, 100]} hide />
        <YAxis type="category" dataKey="skill" width={96} {...axis} />
        <Tooltip cursor={false} contentStyle={tooltipStyle} formatter={(value, _name, item) => [`${Number(value).toFixed(1)} / 100 from ${item.payload.answers} answers`, 'Average']} />
        <Bar dataKey="score" radius={[0, 6, 6, 0]} barSize={22} isAnimationActive={false}>
          <LabelList dataKey="score" position="right" formatter={(value) => Number(value).toFixed(0)} />
        </Bar>
      </BarChart>
    </ResponsiveContainer></div>
  }
  return <div className="chart chart-activity" aria-hidden="true"><ResponsiveContainer width="100%" height={200}>
    <BarChart accessibilityLayer={false} data={props.data} margin={{ top: 12, right: 8, bottom: 0, left: -26 }}>
      <CartesianGrid vertical={false} />
      <XAxis dataKey="week" {...axis} />
      <YAxis allowDecimals={false} {...axis} />
      <Tooltip cursor={false} contentStyle={tooltipStyle} formatter={(value) => [value, 'Sessions']} />
      <Bar dataKey="sessions" radius={[6, 6, 0, 0]} barSize={26} isAnimationActive={false} />
    </BarChart>
  </ResponsiveContainer></div>
}
