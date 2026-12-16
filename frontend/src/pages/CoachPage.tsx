import ProgressPanel from '../components/ProgressPanel'
import { usePageTitle } from '../hooks/usePageTitle'

export default function CoachPage({ token }: { token: string }) {
  usePageTitle('Progress & coach')
  return <ProgressPanel token={token} />
}
