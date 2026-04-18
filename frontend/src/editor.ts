import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands'
import { python } from '@codemirror/lang-python'
import { EditorState } from '@codemirror/state'
import { EditorView, keymap, lineNumbers } from '@codemirror/view'

const editorTheme = EditorView.theme({
  '&': {
    height: '100%',
    minHeight: '0',
    backgroundColor: '#131311',
    color: '#f2eee6',
    fontFamily: '"Iosevka Custom", "JetBrains Mono", ui-monospace, monospace',
    fontSize: '14px',
  },
  '.cm-scroller': {
    height: '100%',
    minHeight: '0',
    overflow: 'auto',
  },
  '.cm-content': {
    padding: '1rem 0',
  },
  '.cm-line': {
    padding: '0 1rem 0 0.75rem',
  },
  '.cm-gutters': {
    backgroundColor: '#171715',
    color: '#766f61',
    borderRight: '1px solid #2b2b28',
  },
  '.cm-activeLine': {
    backgroundColor: '#1b1c18',
  },
  '.cm-activeLineGutter': {
    backgroundColor: '#1b1c18',
  },
  '.cm-selectionBackground': {
    backgroundColor: '#3c4331 !important',
  },
  '.cm-cursor': {
    borderLeftColor: '#ffb347',
  },
})

export class ScriptEditor {
  private readonly view: EditorView
  private applyingRemoteValue = false

  constructor(parent: HTMLElement, initialValue: string, onChange: (value: string) => void) {
    this.view = new EditorView({
      parent,
      state: EditorState.create({
        doc: initialValue,
        extensions: [
          lineNumbers(),
          history(),
          keymap.of([indentWithTab, ...defaultKeymap, ...historyKeymap]),
          python(),
          editorTheme,
          EditorView.updateListener.of((update) => {
            if (this.applyingRemoteValue || !update.docChanged) {
              return
            }

            onChange(update.state.doc.toString())
          }),
        ],
      }),
    })
  }

  getValue(): string {
    return this.view.state.doc.toString()
  }

  setValue(value: string): void {
    if (value === this.getValue()) {
      return
    }

    this.applyingRemoteValue = true
    this.view.dispatch({
      changes: {
        from: 0,
        to: this.view.state.doc.length,
        insert: value,
      },
    })
    this.applyingRemoteValue = false
  }

  hasFocus(): boolean {
    return this.view.hasFocus
  }
}
