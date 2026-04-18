import './style.css'

import { fetchState, reloadWorkspace, updateScript } from './api'
import { ScriptEditor } from './editor'
import type { BuildState } from './types'
import { CadViewer } from './viewer'

const app = document.querySelector<HTMLDivElement>('#app')

if (!app) {
  throw new Error('App root was not found.')
}

app.innerHTML = `
  <div class="shell">
    <aside class="panel editor-panel">
      <div class="panel-header">
        <div>
          <p class="eyebrow">CadQuery Script</p>
          <h1>Agent CAD</h1>
        </div>
        <div class="status-stack">
          <span id="connection-pill" class="pill pill-neutral">connecting</span>
          <span id="build-pill" class="pill pill-neutral">starting</span>
        </div>
      </div>

      <div class="meta-grid">
        <div>
          <span class="meta-label">Source</span>
          <code id="script-path" class="meta-value meta-code">backend/models/current.py</code>
        </div>
        <div>
          <span class="meta-label">Last Build</span>
          <span id="updated-at" class="meta-value">pending</span>
        </div>
      </div>

      <div id="editor" class="editor-root"></div>

      <div id="error-panel" class="error-panel hidden">
        <p class="error-title">Build Error</p>
        <pre id="error-text"></pre>
      </div>
    </aside>

    <main class="panel viewer-panel">
      <div class="panel-header panel-header-tight viewer-header">
        <div>
          <p class="eyebrow">Preview</p>
          <h2>Live Render</h2>
        </div>
        <div class="viewer-side">
          <p class="viewer-note">
            Autosaves after a short pause. File edits outside the browser also trigger rebuilds. For assemblies, click a part to move it.
          </p>
          <div class="action-row">
            <button id="reload-workspace" class="action-button action-button-primary" type="button">
              Reload From Disk
            </button>
            <button id="reset-parts" class="action-button action-button-secondary" type="button" disabled>
              Reset Parts
            </button>
            <a id="export-step" class="action-button action-button-secondary disabled" href="#" download aria-disabled="true">
              Export STEP
            </a>
            <a id="export-preview" class="action-button action-button-secondary disabled" href="#" download aria-disabled="true">
              Download Preview
            </a>
          </div>
        </div>
      </div>

      <div id="viewer" class="viewer-canvas"></div>
    </main>
  </div>
`

const editorRoot = mustQuery<HTMLElement>('#editor')
const viewerRoot = mustQuery<HTMLElement>('#viewer')
const buildPill = mustQuery<HTMLElement>('#build-pill')
const connectionPill = mustQuery<HTMLElement>('#connection-pill')
const scriptPath = mustQuery<HTMLElement>('#script-path')
const updatedAt = mustQuery<HTMLElement>('#updated-at')
const errorPanel = mustQuery<HTMLElement>('#error-panel')
const errorText = mustQuery<HTMLElement>('#error-text')
const reloadWorkspaceButton = mustQuery<HTMLButtonElement>('#reload-workspace')
const resetPartsButton = mustQuery<HTMLButtonElement>('#reset-parts')
const exportStepLink = mustQuery<HTMLAnchorElement>('#export-step')
const exportPreviewLink = mustQuery<HTMLAnchorElement>('#export-preview')

const viewer = new CadViewer(viewerRoot)

let lastRenderedVersion = -1
let lastSavedScript = ''
let pendingSaveTimer: number | undefined
let localDirty = false

const editor = new ScriptEditor(editorRoot, '', (value) => {
  localDirty = value !== lastSavedScript
  window.clearTimeout(pendingSaveTimer)
  pendingSaveTimer = window.setTimeout(() => {
    void saveScript(value)
  }, 450)
})

reloadWorkspaceButton.addEventListener('click', () => {
  void handleReloadFromDisk()
})

resetPartsButton.addEventListener('click', () => {
  viewer.resetAssemblyTransforms()
})

for (const link of [exportStepLink, exportPreviewLink]) {
  link.addEventListener('click', (event) => {
    if (link.getAttribute('aria-disabled') === 'true') {
      event.preventDefault()
    }
  })
}

void bootstrap()

window.addEventListener('beforeunload', () => {
  viewer.dispose()
})

async function bootstrap(): Promise<void> {
  const state = await fetchState()
  applyState(state, { allowEditorReset: true })
  connectWebSocket()
}

async function saveScript(script: string): Promise<void> {
  setConnection('saving', 'neutral')

  try {
    const state = await updateScript(script)
    lastSavedScript = state.script
    localDirty = editor.getValue() !== lastSavedScript
    applyState(state, { allowEditorReset: true })
    setConnection('connected', 'ready')
  } catch (error) {
    setConnection('save failed', 'error')
    console.error(error)
  }
}

async function handleReloadFromDisk(): Promise<void> {
  if (localDirty && !window.confirm('Discard unsaved editor changes and reload from disk?')) {
    return
  }

  setConnection('reloading', 'neutral')

  try {
    const state = await reloadWorkspace()
    applyState(state, { allowEditorReset: true })
    setConnection('connected', 'ready')
  } catch (error) {
    setConnection('reload failed', 'error')
    console.error(error)
  }
}

function connectWebSocket(): void {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const socket = new WebSocket(`${protocol}//${window.location.host}/ws`)

  socket.addEventListener('open', () => {
    setConnection('connected', 'ready')
  })

  socket.addEventListener('message', (event) => {
    const state = JSON.parse(event.data) as BuildState
    applyState(state, {
      allowEditorReset: !localDirty || !editor.hasFocus(),
    })
  })

  socket.addEventListener('close', () => {
    setConnection('reconnecting', 'neutral')
    window.setTimeout(connectWebSocket, 1000)
  })
}

function applyState(state: BuildState, options: { allowEditorReset: boolean }): void {
  setBuildStatus(state.status)
  syncActions(state)
  scriptPath.textContent = compactPath(state.script_path)
  scriptPath.setAttribute('title', state.script_path)

  const formattedTimestamp = state.updated_at ? formatTimestamp(state.updated_at) : 'pending'
  updatedAt.textContent = formattedTimestamp
  updatedAt.setAttribute('title', state.updated_at ? formatTimestampLong(state.updated_at) : 'pending')

  if (options.allowEditorReset && state.script !== editor.getValue()) {
    editor.setValue(state.script)
    lastSavedScript = state.script
    localDirty = false
  }

  if (state.error) {
    errorPanel.classList.remove('hidden')
    errorText.textContent = state.error
  } else {
    errorPanel.classList.add('hidden')
    errorText.textContent = ''
  }

  if (state.status === 'ready' && state.version !== lastRenderedVersion && state.model_url && state.model_format) {
    lastRenderedVersion = state.version
    void viewer.loadModel(state.model_url, state.model_format).catch((error) => {
      console.error(error)
      errorPanel.classList.remove('hidden')
      errorText.textContent = String(error)
    })
  }
}

function setConnection(label: string, tone: 'neutral' | 'ready' | 'error'): void {
  connectionPill.textContent = label
  connectionPill.className = `pill ${pillClassForTone(tone)}`
}

function setBuildStatus(status: BuildState['status']): void {
  buildPill.textContent = status

  if (status === 'ready') {
    buildPill.className = 'pill pill-ready'
    return
  }

  if (status === 'error') {
    buildPill.className = 'pill pill-error'
    return
  }

  buildPill.className = 'pill pill-neutral'
}

function syncActions(state: BuildState): void {
  reloadWorkspaceButton.disabled = state.status === 'building'
  resetPartsButton.disabled = state.model_format !== 'glb'

  const exportsByKey = new Map(state.exports.map((item) => [item.key, item]))
  setExportLink(exportStepLink, exportsByKey.get('step'), 'Export STEP')

  const previewKey = state.model_format
  const previewExport = previewKey ? exportsByKey.get(previewKey) : undefined
  const previewLabel = previewKey ? `Download ${previewKey.toUpperCase()}` : 'Download Preview'
  setExportLink(exportPreviewLink, previewExport, previewLabel)
}

function setExportLink(link: HTMLAnchorElement, option: BuildState['exports'][number] | undefined, fallbackLabel: string): void {
  link.textContent = option?.label ?? fallbackLabel

  if (option) {
    link.href = option.url
    link.setAttribute('download', '')
    link.setAttribute('aria-disabled', 'false')
    link.classList.remove('disabled')
    return
  }

  link.href = '#'
  link.setAttribute('aria-disabled', 'true')
  link.classList.add('disabled')
}

function pillClassForTone(tone: 'neutral' | 'ready' | 'error'): string {
  if (tone === 'ready') {
    return 'pill-ready'
  }

  if (tone === 'error') {
    return 'pill-error'
  }

  return 'pill-neutral'
}

function formatTimestamp(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(value))
}

function formatTimestampLong(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'medium',
  }).format(new Date(value))
}

function compactPath(value: string): string {
  const normalized = value.replaceAll('\\', '/')
  const segments = normalized.split('/').filter(Boolean)

  if (segments.length <= 3) {
    return normalized
  }

  return segments.slice(-3).join('/')
}

function mustQuery<T extends Element>(selector: string): T {
  const element = document.querySelector<T>(selector)
  if (!element) {
    throw new Error(`Missing required element: ${selector}`)
  }

  return element
}
