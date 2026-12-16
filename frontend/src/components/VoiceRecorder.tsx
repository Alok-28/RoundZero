import { useEffect, useRef, useState } from 'react'
import { apiRequest } from '../services/api'

type Transcript = {
  text: string
  language: string
  duration_seconds: number
  session_version: number
  question_id: string
}

type Props = {
  sessionId: string
  token: string
  disabled?: boolean
  onTranscript: (result: Transcript) => void
  onError: (message: string) => void
  /** True when the server sends audio to a cloud speech service (Groq). */
  cloud?: boolean
}

const MAX_AUDIO_BYTES = 10 * 1024 * 1024
const MAX_RECORDING_MS = 119_000
const MIME_OPTIONS = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4', 'audio/webm']

export default function VoiceRecorder({ sessionId, token, disabled, onTranscript, onError, cloud = false }: Props) {
  const [status, setStatus] = useState<'idle' | 'recording' | 'uploading'>('idle')
  const recorderRef = useRef<MediaRecorder | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const cancelledRef = useRef(false)
  const mountedRef = useRef(true)

  function releaseMicrophone() {
    if (timerRef.current) clearTimeout(timerRef.current)
    timerRef.current = null
    streamRef.current?.getTracks().forEach(track => track.stop())
    streamRef.current = null
    recorderRef.current = null
  }

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      cancelledRef.current = true
      if (recorderRef.current?.state === 'recording') recorderRef.current.stop()
      releaseMicrophone()
    }
  }, [])

  async function upload(blob: Blob, mime: string) {
    if (blob.size > MAX_AUDIO_BYTES) {
      onError('Recording exceeds 10 MB. Please record a shorter answer or type it.')
      setStatus('idle')
      return
    }
    if (blob.size === 0) {
      onError('No audio was recorded. You can type your answer instead.')
      setStatus('idle')
      return
    }
    setStatus('uploading')
    try {
      const form = new FormData()
      form.append('consent', 'true')
      form.append('file', blob, mime.includes('mp4') ? 'answer.mp4' : mime.includes('ogg') ? 'answer.ogg' : 'answer.webm')
      const result = await apiRequest<Transcript>(`/interviews/${sessionId}/audio/transcribe`, token, { method: 'POST', body: form })
      if (mountedRef.current) onTranscript(result)
    } catch (error) {
      if (mountedRef.current) onError(error instanceof Error ? error.message : 'Transcription failed. Type your answer instead.')
    } finally {
      if (mountedRef.current) setStatus('idle')
    }
  }

  async function start() {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      onError('Recording is unavailable in this browser. Type your answer instead.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const mime = MIME_OPTIONS.find(option => MediaRecorder.isTypeSupported(option))
      const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined)
      const actualMime = recorder.mimeType || mime || ''
      if (!actualMime.startsWith('audio/')) {
        releaseMicrophone()
        onError('This browser uses an unsupported recording format. Type your answer instead.')
        return
      }
      cancelledRef.current = false
      chunksRef.current = []
      recorderRef.current = recorder
      recorder.ondataavailable = event => { if (event.data.size) chunksRef.current.push(event.data) }
      recorder.onerror = () => {
        cancelledRef.current = true
        releaseMicrophone()
        if (mountedRef.current) { setStatus('idle'); onError('Recording stopped unexpectedly. Type your answer instead.') }
      }
      recorder.onstop = () => {
        const cancelled = cancelledRef.current
        const blob = new Blob(chunksRef.current, { type: actualMime })
        chunksRef.current = []
        releaseMicrophone()
        if (cancelled || !mountedRef.current) { if (mountedRef.current) setStatus('idle'); return }
        void upload(blob, actualMime)
      }
      recorder.start(250)
      setStatus('recording')
      timerRef.current = setTimeout(() => { if (recorder.state === 'recording') recorder.stop() }, MAX_RECORDING_MS)
    } catch (error) {
      releaseMicrophone()
      const message = error instanceof DOMException && error.name === 'NotAllowedError'
        ? 'Microphone permission was denied. Type your answer instead.'
        : 'Microphone could not start. Type your answer instead.'
      onError(message)
    }
  }

  function stop() { if (recorderRef.current?.state === 'recording') recorderRef.current.stop() }
  function cancel() {
    cancelledRef.current = true
    if (recorderRef.current?.state === 'recording') recorderRef.current.stop()
    else releaseMicrophone()
    setStatus('idle')
  }

  return <div className="voice-controls" aria-label="Voice answer controls">
    {status === 'idle' && <button type="button" onClick={() => void start()} disabled={disabled}>Record answer</button>}
    {status === 'recording' && <><span role="status" className="recording-dot">Recording…</span><button type="button" onClick={stop}>Stop and transcribe</button><button type="button" onClick={cancel}>Cancel</button></>}
    {status === 'uploading' && <span role="status">{cloud ? 'Transcribing…' : 'Transcribing locally…'}</span>}
    <small>{cloud
      ? 'Microphone access starts only after you click Record. Your recording is sent to Groq for transcription and is not stored by RoundZero.'
      : 'Microphone access starts only after you click Record. Audio is discarded after transcription.'}</small>
  </div>
}
