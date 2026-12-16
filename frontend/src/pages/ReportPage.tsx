import { Link, useParams } from 'react-router-dom'
import ReportPanel from '../components/ReportPanel'
import { usePageTitle } from '../hooks/usePageTitle'

export default function ReportPage({ token }: { token: string }) {
  usePageTitle('Report')
  const { id = '' } = useParams()
  return <>
    <div className="page-head"><h1 tabIndex={-1}>Coaching report</h1>
      <p className="lead"><Link to={`/interviews/${id}`}>← Back to the interview</Link></p></div>
    <div className="card"><ReportPanel sessionId={id} token={token} /></div>
  </>
}
