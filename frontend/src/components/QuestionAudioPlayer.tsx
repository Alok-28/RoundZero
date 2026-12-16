import { useEffect, useRef, useState } from 'react'
import { apiFetch, ApiError } from '../services/api'

type Props = { sessionId: string; questionId: string; question: string; token: string; disabled?: boolean; onPlayingChange?: (playing: boolean) => void; serverVoice?: boolean }

export default function QuestionAudioPlayer({ sessionId, questionId, question, token, disabled, onPlayingChange, serverVoice = true }: Props) {
  const [status, setStatus] = useState<'idle' | 'loading' | 'playing'>('idle')
  const [message, setMessage] = useState('')
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const urlRef = useRef<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)

  function stop() {
    abortRef.current?.abort()
    abortRef.current = null
    audioRef.current?.pause()
    audioRef.current = null
    if (urlRef.current) URL.revokeObjectURL(urlRef.current)
    urlRef.current = null
    window.speechSynthesis?.cancel()
    setStatus('idle')
    onPlayingChange?.(false)
  }

  useEffect(() => () => {
    abortRef.current?.abort()
    audioRef.current?.pause()
    if (urlRef.current) URL.revokeObjectURL(urlRef.current)
    window.speechSynthesis?.cancel()
    onPlayingChange?.(false)
  }, [sessionId, questionId, onPlayingChange])

  function browserFallback(intended = false) {
    if (!('speechSynthesis' in window)) {
      setMessage('Voice playback unavailable. Read the question on screen.')
      setStatus('idle')
      return
    }
    setMessage(intended ? "Using your browser's voice." : 'Local voice unavailable; using browser voice.')
    const utterance = new SpeechSynthesisUtterance(question)
    utterance.lang = 'en-US'
    utterance.onend = () => { setStatus('idle'); onPlayingChange?.(false) }
    utterance.onerror = () => { setMessage('Browser voice failed. Read the question on screen.'); setStatus('idle'); onPlayingChange?.(false) }
    window.speechSynthesis.speak(utterance)
    setStatus('playing')
    onPlayingChange?.(true)
  }

  async function play() {
    setMessage('')
    setStatus('loading')
    if (!serverVoice) { browserFallback(true); return }
    const controller = new AbortController()
    abortRef.current = controller
    try {
      const response = await apiFetch(`/interviews/${sessionId}/audio/speak`, token, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question_id: questionId }), signal: controller.signal,
      })
      if (!response.ok) {
        let detail = `Voice request failed (${response.status})`
        try { const body = await response.json(); if (typeof body.detail === 'string') detail = body.detail } catch { /* Keep status. */ }
        throw new ApiError(response.status, detail)
      }
      const blob = await response.blob()
      if (controller.signal.aborted) return
      if (!blob.type.startsWith('audio/') || blob.size === 0) throw new Error('Invalid voice response')
      const url = URL.createObjectURL(blob)
      urlRef.current = url
      const audio = new Audio(url)
      audioRef.current = audio
      audio.onended = stop
      audio.onerror = () => { stop(); setMessage('Audio playback failed. Read the question on screen.') }
      await audio.play()
      if (!controller.signal.aborted) { setStatus('playing'); onPlayingChange?.(true) }
    } catch (error) {
      if (controller.signal.aborted) return
      stop()
      if (error instanceof ApiError && error.status === 401) setMessage('Sign in again to play the question.')
      else browserFallback()
    }
  }

  return <div className="question-audio" aria-label="Question audio controls">
    {status === 'idle' ? <button type="button" onClick={() => void play()} disabled={disabled}>▶ Play question</button>
      : <button type="button" onClick={stop}>{status === 'loading' ? 'Cancel voice' : '■ Stop voice'}</button>}
    {status === 'loading' && <span role="status">Preparing local voice…</span>}
    {message && <span role="status">{message}</span>}
  </div>
}
