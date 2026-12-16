import { useEffect, useState } from 'react'
import { apiBase } from './api'

/** What the API server can do (GET /api/v1/config). Local defaults apply if it cannot be read. */
export type ServerConfig = {
  cloud_model: boolean
  model_provider: 'local' | 'groq'
  speech_to_text: 'local' | 'cloud' | 'off'
  server_voice: boolean
  retrieval: 'embeddings' | 'keyword' | 'off'
}

export const LOCAL_CONFIG: ServerConfig = { cloud_model: false, model_provider: 'local', speech_to_text: 'local', server_voice: true, retrieval: 'embeddings' }

let cached: Promise<ServerConfig> | null = null

function parse(value: unknown): ServerConfig {
  const body = (value ?? {}) as Partial<ServerConfig>
  return {
    cloud_model: body.cloud_model === true,
    model_provider: body.model_provider === 'groq' ? 'groq' : 'local',
    speech_to_text: body.speech_to_text === 'cloud' || body.speech_to_text === 'off' ? body.speech_to_text : 'local',
    server_voice: body.server_voice !== false,
    retrieval: body.retrieval === 'keyword' || body.retrieval === 'off' ? body.retrieval : 'embeddings',
  }
}

export function loadServerConfig(): Promise<ServerConfig> {
  cached ??= fetch(`${apiBase}/api/v1/config`)
    .then(response => (response.ok ? response.json() : null))
    .then(parse)
    .catch(() => { cached = null; return LOCAL_CONFIG })
  return cached
}

export function resetServerConfigForTests() { cached = null }

export function useServerConfig(): ServerConfig | null {
  const [config, setConfig] = useState<ServerConfig | null>(null)
  useEffect(() => {
    let active = true
    void loadServerConfig().then(value => { if (active) setConfig(value) })
    return () => { active = false }
  }, [])
  return config
}
