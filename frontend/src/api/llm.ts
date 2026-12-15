import request from '@/utils/request'

export type LlmFeature = 'page_agent' | 'release_note_summary'

export interface LlmConfig {
  enabled: boolean
  model: string
  base_url: string
}

export const llmApi = {
  /** Fetch one feature's effective LLM configuration (apiKey excluded) */
  getConfig(feature: LlmFeature = 'page_agent'): Promise<LlmConfig> {
    return request.get('/llm/config', { params: { feature } })
  },
}
