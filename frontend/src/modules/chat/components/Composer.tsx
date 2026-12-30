import { Paperclip } from 'lucide-react'
import {
  Suspense,
  useEffect,
  useLayoutEffect,
  useRef,
  type KeyboardEvent,
  type RefObject,
} from 'react'

import { ModelMenu } from '@/modules/models'
import { PHONE, useMediaQuery } from '@/shared/hooks/useMediaQuery'
import { Button } from '@/shared/ui/Button'
import { IconButton } from '@/shared/ui/IconButton'

import { addFileNames, type AttachedPdf } from '../hooks/useAttachments'
import { Attachments } from './Attachments'
import styles from './Composer.module.css'

const MAX_CHARS = 8000

type ComposerProps = {
  input: RefObject<HTMLTextAreaElement | null>
  text: string
  onChange: (text: string) => void
  files: AttachedPdf[]
  onAttach: (files: File[]) => void
  onDetach: (id: number) => void
  onSend: (question: string) => void
  /** Set while an answer is being written. */
  onStop?: () => void
  /** The chat is still loading. */
  disabled?: boolean
}

function fitHeight(element: HTMLElement) {
  element.style.height = 'auto'
  element.style.height = `${element.scrollHeight}px`
}

/** The message box. */
export function Composer(props: ComposerProps) {
  const { input, text, onChange, files, onAttach, onDetach, onSend, onStop, disabled } = props
  const fileInput = useRef<HTMLInputElement>(null)
  const actions = useRef<HTMLDivElement>(null)
  const isPhone = useMediaQuery(PHONE)
  const question = text.trim() && addFileNames(text.trim(), files)
  const length = [...question].length // an emoji counts as one, as on the server
  // The assistant would not find a PDF that is still being read
  const isReading = files.some(({ status }) => status === 'reading')
  const canSend = question !== '' && length <= MAX_CHARS && !isReading && !onStop && !disabled

  // Grow with the text. The styles limit the height
  useLayoutEffect(() => {
    if (input.current) fitHeight(input.current)
  }, [input, text])

  // On a phone this would open the keyboard and hide half of the page
  useEffect(() => {
    if (!isPhone) input.current?.focus()
  }, [input, isPhone])

  function send() {
    if (!canSend) return
    onSend(question)
    input.current?.focus()
  }

  function onKeyDown(event: KeyboardEvent) {
    // Phones have no Shift + Enter, so there Enter makes a new line.
    // While composing, Enter only confirms a word, for example in Japanese
    if (event.key !== 'Enter' || event.shiftKey || isPhone || event.nativeEvent.isComposing) return
    event.preventDefault()
    send()
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        send()
      }}
      className={styles.composer}
    >
      <textarea
        ref={input}
        aria-label="Message"
        placeholder="Ask a question or describe a task"
        rows={1}
        value={text}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={onKeyDown}
        className={styles.input}
      />
      {files.length > 0 && <Attachments files={files} onRemove={onDetach} />}
      <input
        ref={fileInput}
        type="file"
        accept=".pdf,application/pdf"
        multiple
        hidden
        aria-label="PDF files"
        onChange={(event) => {
          onAttach([...(event.target.files ?? [])])
          event.target.value = '' // so the same file can be chosen again
        }}
      />
      {length > MAX_CHARS && (
        <p role="alert" className={styles.tooLong}>
          Too long: {length.toLocaleString('en')} of {MAX_CHARS.toLocaleString('en')} characters
        </p>
      )}
      <div ref={actions} className={styles.actions}>
        {isPhone ? (
          <IconButton label="Attach PDF" onClick={() => fileInput.current?.click()}>
            <Paperclip size={16} aria-hidden="true" />
          </IconButton>
        ) : (
          <Button variant="plain" onClick={() => fileInput.current?.click()}>
            <Paperclip size={14} aria-hidden="true" />
            Attach PDF
          </Button>
        )}
        <Suspense>
          <ModelMenu anchor={actions} />
        </Suspense>
        {onStop ? (
          <Button key="stop" onClick={onStop} className={styles.send}>
            Stop
          </Button>
        ) : (
          <Button
            key="send"
            type="submit"
            variant="primary"
            disabled={!canSend}
            className={styles.send}
          >
            Send
          </Button>
        )}
      </div>
    </form>
  )
}
