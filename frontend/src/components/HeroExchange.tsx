import { useEffect, useState } from 'react'

const QUESTION = 'Your resume says you cut API latency by 40%. What did you measure, and how did you know the fix worked?'
const ANSWER = 'We tracked p95 latency per endpoint, found an N+1 query in the orders API, batched it, and compared a week of p95 before and after.'
const RUBRIC = [
  { name: 'Accuracy', score: 4 }, { name: 'Relevance', score: 5 },
  { name: 'Completeness', score: 3 }, { name: 'Clarity', score: 4 },
]
const BARS = [6, 14, 9, 18, 12, 22, 16, 10, 20, 13, 8, 17, 11, 19, 7, 15, 12, 9, 16, 6]

type Phase = 'asking' | 'listening' | 'scoring' | 'done'

function reducedMotion() {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/** Illustrative example of one interview turn: question, spoken answer, rubric. Not live data. */
export default function HeroExchange() {
  const [run, setRun] = useState(0)
  const [typed, setTyped] = useState(() => (reducedMotion() ? QUESTION.length : 0))
  const [phase, setPhase] = useState<Phase>(() => (reducedMotion() ? 'done' : 'asking'))

  useEffect(() => {
    if (reducedMotion()) { setTyped(QUESTION.length); setPhase('done'); return }
    setTyped(0); setPhase('asking')
    const timers: number[] = []
    for (let i = 1; i <= QUESTION.length; i += 1) timers.push(window.setTimeout(() => setTyped(i), 400 + i * 28))
    const typedAt = 400 + QUESTION.length * 28
    timers.push(window.setTimeout(() => setPhase('listening'), typedAt + 500))
    timers.push(window.setTimeout(() => setPhase('scoring'), typedAt + 3300))
    timers.push(window.setTimeout(() => setPhase('done'), typedAt + 4600))
    return () => timers.forEach(window.clearTimeout)
  }, [run])

  const answered = phase === 'scoring' || phase === 'done'
  return <figure className="exchange" aria-label="Example of one interview turn">
    <div className="exchange-head"><span className="exchange-dot" aria-hidden="true" />Technical round, question 3 of 8<span className="exchange-tag">Example</span></div>
    <p className="exchange-q"><span className="speaker">Interviewer</span>
      <span aria-hidden="true">{QUESTION.slice(0, typed)}<span className={typed < QUESTION.length ? 'caret' : 'caret done'} /></span>
      <span className="sr-only">{QUESTION}</span></p>
    <div className={`exchange-a${phase === 'asking' ? ' waiting' : ''}`}>
      <span className="speaker">You</span>
      {phase === 'listening' ? <div className="wave" aria-label="Recording your answer">{BARS.map((h, i) => <i key={i} style={{ height: h * 1.6, animationDelay: `${i * 60}ms` }} />)}</div>
        : <p>{answered ? ANSWER : 'Press record when you are ready.'}</p>}
    </div>
    <div className={`exchange-rubric${answered ? ' shown' : ''}`} aria-hidden={!answered}>
      {RUBRIC.map(item => <div className="rubric-row" key={item.name}><span>{item.name}</span>
        <span className="rubric-track"><span className="rubric-fill" style={{ width: answered ? `${item.score * 20}%` : 0 }} /></span><b>{item.score}/5</b></div>)}
      <p className="exchange-gap">Missing: the baseline you compared against. Say what p95 was before.</p>
    </div>
    <figcaption><button type="button" className="link-button" onClick={() => setRun(value => value + 1)}>Replay example</button></figcaption>
  </figure>
}
