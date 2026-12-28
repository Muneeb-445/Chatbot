import { memo } from 'react'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'

import styles from './Markdown.module.css'

type Node = { type: string; value?: string; children?: Node[] }

/** HTML from answers is shown as text, except <br>, which models write inside tables. */
function lineBreaks() {
  return function change(node: Node) {
    node.children?.forEach(change)
    if (node.type === 'html' && /^<br\s*\/?>$/i.test(node.value ?? '')) node.type = 'break'
  }
}

const COMPONENTS: Components = {
  // The page already has h1 and h2
  h1: ({ children }) => <h3>{children}</h3>,
  h2: ({ children }) => <h3>{children}</h3>,
  h3: ({ children }) => <h4>{children}</h4>,
  h4: ({ children }) => <h5>{children}</h5>,
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ),
  // Loading a picture could send private text to another server as part of its address
  img: ({ alt }) => <>{alt}</>,
  table: ({ children }) => (
    <div className={styles.table}>
      <table>{children}</table>
    </div>
  ),
}
const PLUGINS = [remarkGfm, lineBreaks]

/** An answer. Only drawn again when its text changes. */
export const Markdown = memo(function Markdown({ text }: { text: string }) {
  return (
    <div className={styles.markdown}>
      <ReactMarkdown remarkPlugins={PLUGINS} components={COMPONENTS}>
        {text}
      </ReactMarkdown>
    </div>
  )
})
