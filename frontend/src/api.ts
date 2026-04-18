import type { BuildState } from './types'

export async function fetchState(): Promise<BuildState> {
  const response = await fetch('/api/state')
  if (!response.ok) {
    throw new Error(`Failed to fetch state: ${response.status}`)
  }

  return response.json() as Promise<BuildState>
}

export async function updateScript(script: string): Promise<BuildState> {
  const response = await fetch('/api/script', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ script }),
  })

  if (!response.ok) {
    throw new Error(`Failed to update script: ${response.status}`)
  }

  return response.json() as Promise<BuildState>
}

export async function reloadWorkspace(): Promise<BuildState> {
  const response = await fetch('/api/reload', {
    method: 'POST',
  })

  if (!response.ok) {
    throw new Error(`Failed to reload workspace: ${response.status}`)
  }

  return response.json() as Promise<BuildState>
}
