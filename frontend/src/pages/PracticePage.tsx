import { useNavigate, useParams } from 'react-router-dom'
import PracticePanel from '../components/PracticePanel'
import { usePageTitle } from '../hooks/usePageTitle'

export default function PracticePage({ token, targetRole }: { token: string; targetRole?: string | null }) {
  usePageTitle('Practice')
  const { id } = useParams()
  const navigate = useNavigate()
  const sessionId = id && id !== 'new' ? id : undefined
  return <PracticePanel token={token} targetRole={targetRole} initialSessionId={sessionId}
    onSessionChange={next => navigate(next ? `/interviews/${next}` : '/interviews/new', { replace: !!sessionId && !!next })} />
}
