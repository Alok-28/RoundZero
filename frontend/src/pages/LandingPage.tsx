import { Link } from 'react-router-dom'
import HeroExchange from '../components/HeroExchange'
import { usePageTitle } from '../hooks/usePageTitle'

const STEPS = [
  { title: 'Add your resume', text: 'Upload a PDF or type your skills. You can correct anything it reads wrong.' },
  { title: 'Answer out loud or type', text: 'Listen to the question, speak your answer, fix the transcript, then submit.' },
  { title: 'Get asked the follow-up', text: 'A vague answer gets a clarifying question; a strong one gets a harder one.' },
  { title: 'Read what to fix', text: 'Each answer is scored against a rubric, quoting your own words as evidence.' },
]

const ROUNDS = [
  { name: 'Technical', sample: 'How would you find out why a query became slow after a release?', detail: 'Python, SQL, data structures and ML fundamentals, checked against curated documentation.' },
  { name: 'HR', sample: 'Tell me about a time you disagreed with a teammate. What did you do?', detail: 'Scored for structure (situation, task, action, result), relevance and specifics.' },
  { name: 'Resume', sample: 'You list a FastAPI project. What would you change if it had ten times the users?', detail: 'Questions come from your own projects, so you rehearse the stories you will actually tell.' },
]

export default function LandingPage() {
  usePageTitle('Practise interviews out loud')
  return <div className="landing">
    <section className="hero" aria-labelledby="hero-heading">
      <div className="hero-copy">
        <h1 id="hero-heading" tabIndex={-1}>Practise the interview before the interview.</h1>
        <p className="hero-lead">Mock interviews that read your resume, listen to your answers and show you exactly what to fix. Built for placement season, and it runs on your own computer.</p>
        <div className="hero-actions">
          <Link className="button primary large" to="/login">Start practising</Link>
          <a className="button large" href="#how">See how a session works</a>
        </div>
        <ul className="hero-facts">
          <li>No paid API key</li><li>Voice or text</li><li>Your answers stay on your machine</li>
        </ul>
      </div>
      <HeroExchange />
    </section>

    <section id="how" className="band" aria-labelledby="how-heading">
      <h2 id="how-heading">How a session works</h2>
      <ol className="steps">{STEPS.map(step => <li key={step.title}><h3>{step.title}</h3><p>{step.text}</p></li>)}</ol>
    </section>

    <section className="band rounds" aria-labelledby="rounds-heading">
      <div className="rounds-intro"><h2 id="rounds-heading">Three kinds of rounds</h2><p>Pick one per session, with easy, medium, hard or adaptive difficulty and a 5, 15 or 30 minute target.</p></div>
      <dl className="round-list">{ROUNDS.map(round => <div key={round.name} className="round">
        <dt>{round.name}</dt>
        <dd><q>{round.sample}</q><p>{round.detail}</p></dd>
      </div>)}</dl>
    </section>

    <section className="band evidence" aria-labelledby="evidence-heading">
      <div><h2 id="evidence-heading">Feedback you can check</h2>
        <p>Every score points back to something you said. When the evidence is thin, the report says so instead of inventing a number.</p></div>
      <figure className="evidence-card" aria-label="Example report excerpt">
        <blockquote>I would run <mark>EXPLAIN ANALYZE</mark>, look for a sequential scan, and <mark>add a composite index</mark> on the filter columns.</blockquote>
        <figcaption>
          <p><strong>Accuracy 4/5.</strong> Correct diagnosis and a sensible fix.</p>
          <p><strong>Study next:</strong> what the index costs on every write.</p>
          <p className="source">Source: PostgreSQL documentation, Multicolumn Indexes</p>
        </figcaption>
      </figure>
    </section>

    <section className="local" aria-labelledby="local-heading">
      <h2 id="local-heading">It stays on your computer</h2>
      <div className="local-points">
        <p>Questions come from a local model, speech is transcribed locally, and questions are spoken by a local voice.</p>
        <p>Your PDF and your recordings are not kept. Only the context you approve and the answers you submit are saved.</p>
        <p>Delete any interview or resume, and its report and progress go with it. Scores are coaching, never a hiring decision.</p>
      </div>
    </section>

    <section className="closing" aria-labelledby="closing-heading">
      <h2 id="closing-heading">Your next interview is coming. Rehearse it today.</h2>
      <Link className="button primary large" to="/login">Create a free account</Link>
    </section>
  </div>
}
