import { Link } from 'react-router-dom'
import { ArrowRight, BookOpen, Brain, Check, FileSearch, Mic, ShieldCheck, TrendingUp } from 'lucide-react'
import HeroExchange from '../components/HeroExchange'
import Spot from '../components/Spot'
import BlurText from '../components/reactbits/BlurText/BlurText'
import CountUp from '../components/reactbits/CountUp/CountUp'
import DotGrid from '../components/reactbits/DotGrid/DotGrid'
import ShinyText from '../components/reactbits/ShinyText/ShinyText'
import { useResolvedTheme } from '../hooks/useResolvedTheme'
import { usePageTitle } from '../hooks/usePageTitle'

const HEADLINE = 'Do a dry run of your next interview.'

const STEPS = [
  { title: 'Add your resume', text: 'Upload a PDF or type your skills. Fix anything it reads wrong before you start.' },
  { title: 'Pick a round', text: 'Technical, HR or resume deep-dive, easy to hard or adaptive, 5 to 30 minutes.' },
  { title: 'Answer out loud', text: 'Hear the question, speak your answer, correct the transcript, submit. Typing works too.' },
  { title: 'Read the debrief', text: 'Rubric scores that quote your own words, what was missing, and a stronger answer.' },
]

const FEATURES = [
  { icon: Brain, title: 'Follow-ups that probe', text: 'A vague answer gets a clarifying question; a strong one gets a harder one. Just like a real panel.' },
  { icon: FileSearch, title: 'Built from your resume', text: 'Questions come from your own projects and the job description you paste, so you rehearse the stories you will tell.' },
  { icon: Mic, title: 'Voice or text', text: 'Push-to-talk with an editable transcript, or type. Questions can be read aloud.' },
  { icon: BookOpen, title: 'Evidence, not vibes', text: 'Every score points to a quote from your answer. When evidence is thin, the report says so instead of guessing.' },
  { icon: TrendingUp, title: 'Progress that sticks', text: 'Skill trends across sessions, gaps that keep coming back, and a short study plan.' },
  { icon: ShieldCheck, title: 'Private by default', text: 'Runs on your own computer with local models. Cloud processing only with your explicit consent.' },
]

const FAQ = [
  { q: 'Is DryRun free?', a: 'Yes. It is open source and runs with free, local models. The hosted demo uses a free cloud model tier with daily limits.' },
  { q: 'Which interviews can I practise?', a: 'Technical rounds (Python, SQL, data structures, ML fundamentals and more), HR or behavioural rounds scored on situation-task-action-result, and resume deep-dives built from your own projects.' },
  { q: 'Is my resume or voice stored?', a: 'Your PDF and recordings are not kept. Only the context you approve and the answers you submit are saved, and you can delete any interview or resume along with its report and progress.' },
  { q: 'Does it judge my accent or appearance?', a: 'No. There is no webcam, emotion or accent scoring. Answers are scored only on what you said, against a written rubric.' },
  { q: 'Is the score a hiring decision?', a: 'No. Scores are coaching estimates to help you practise. DryRun is not a screening or hiring tool.' },
]

export default function LandingPage() {
  usePageTitle('Practise interviews out loud')
  const theme = useResolvedTheme()
  return <div className="landing">
    <section className="hero" aria-labelledby="hero-heading">
      <div className="hero-bg" aria-hidden="true">
        <DotGrid dotSize={3} gap={22} baseColor={theme === 'dark' ? '#2b3a1a' : '#d9d9cc'} activeColor={theme === 'dark' ? '#dda15e' : '#606c38'} proximity={110} />
      </div>
      <div className="hero-copy">
        <span className="badge"><span className="dot" aria-hidden="true" /><ShinyText text="Free and open source · runs on your laptop" speed={3} color={theme === 'dark' ? '#d9d8be' : '#4b5529'} shineColor={theme === 'dark' ? '#ffffff' : '#bc6c25'} /></span>
        <h1 id="hero-heading" tabIndex={-1} className="sr-only">{HEADLINE}</h1>
        <div className="hero-title" aria-hidden="true">
          <BlurText text={HEADLINE} animateBy="words" direction="top" delay={90} className="hero-title-text" />
        </div>
        <p className="hero-lead">A mock interviewer that reads your resume, listens to your answers and pushes back on vague ones. Then it shows you exactly what to fix, before the interview that counts.</p>
        <div className="hero-actions">
          <Link className="button primary large" to="/login">Start a free dry run<ArrowRight aria-hidden="true" /></Link>
          <a className="button large" href="#how">See how it works</a>
        </div>
        <ul className="hero-facts">
          <li><Check aria-hidden="true" />No paid API key</li><li><Check aria-hidden="true" />Voice or text</li><li><Check aria-hidden="true" />Your answers stay yours</li>
        </ul>
      </div>
      <HeroExchange />
    </section>

    <section aria-label="DryRun at a glance" className="stats-strip">
      <div><strong><CountUp to={3} duration={1} /></strong><span>round types: technical, HR, resume</span></div>
      <div><strong><CountUp to={4} duration={1} /></strong><span>rubric dimensions per answer</span></div>
      <div><strong><CountUp to={30} duration={1.2} /><small> min</small></strong><span>longest round, from 5 minutes</span></div>
      <div><strong>₹0</strong><span>to practise, no card needed</span></div>
    </section>

    <section className="manifesto" aria-label="What DryRun is">
      <p><strong>DryRun is a rehearsal room for interviews.</strong> You answer real questions out loud, an AI interviewer pushes for specifics and adapts, and every answer is scored against a rubric with your own words as evidence.</p>
    </section>

    <section id="how" className="section" aria-labelledby="how-heading">
      <h2 id="how-heading">How a session works</h2>
      <p className="section-intro">Four steps, about as long as a real round. Leave and resume any time; every turn is saved.</p>
      <ol className="steps">{STEPS.map(step => <li key={step.title}><h3>{step.title}</h3><p>{step.text}</p></li>)}</ol>
    </section>

    <section id="features" className="section" aria-labelledby="features-heading">
      <h2 id="features-heading">Practice that feels like the real thing</h2>
      <div className="feature-grid">{FEATURES.map(feature => <Spot key={feature.title}><div className="feature">
        <span className="feature-icon" aria-hidden="true"><feature.icon /></span>
        <h3>{feature.title}</h3><p>{feature.text}</p>
      </div></Spot>)}</div>
    </section>

    <section className="section evidence" aria-labelledby="evidence-heading">
      <div><h2 id="evidence-heading" className="section-title">Feedback you can check</h2>
        <p className="section-intro">Scores point back to what you actually said. When the evidence is thin, the report says so instead of inventing a number.</p></div>
      <figure className="evidence-card" aria-label="Example report excerpt">
        <div className="evidence-head"><span className="muted">Question 2 · SQL</span><strong>78<span className="muted">/100</span></strong></div>
        <blockquote>I would run <mark>EXPLAIN ANALYZE</mark>, look for a sequential scan, and <mark>add a composite index</mark> on the filter columns.</blockquote>
        <figcaption>
          <p><strong>Accuracy 4/5.</strong> Correct diagnosis and a sensible fix.</p>
          <p><strong>Study next:</strong> what the index costs on every write.</p>
          <p className="source">Source: PostgreSQL documentation, Multicolumn Indexes</p>
        </figcaption>
      </figure>
    </section>

    <section id="faq" className="section" aria-labelledby="faq-heading">
      <h2 id="faq-heading">Questions</h2>
      <div className="faq">{FAQ.map(item => <details key={item.q}><summary>{item.q}</summary><p>{item.a}</p></details>)}</div>
    </section>

    <section className="closing" aria-labelledby="closing-heading">
      <div><h2 id="closing-heading">Your next interview is coming. Do the dry run today.</h2><p>Free, private, and ready in a minute.</p></div>
      <Link className="button primary large" to="/login">Create a free account<ArrowRight aria-hidden="true" /></Link>
    </section>
  </div>
}
