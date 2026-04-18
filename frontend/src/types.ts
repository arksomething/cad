export interface ExportOption {
  key: 'step' | 'stl' | 'glb'
  label: string
  url: string
}

export interface BuildState {
  status: 'starting' | 'building' | 'ready' | 'error'
  version: number
  error: string | null
  script: string
  script_path: string
  model_format: 'glb' | 'stl' | null
  model_url: string | null
  updated_at: string | null
  exports: ExportOption[]
}
