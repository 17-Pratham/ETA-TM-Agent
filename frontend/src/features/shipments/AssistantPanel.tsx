import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Send, Sparkles, X } from 'lucide-react'
import Markdown from 'react-markdown'
import { askGeneralAssistant, askShipmentAssistant, type AssistantMessage } from './assistantService'
import type { Shipment } from './types'
import Icon from './Icon'

export function AssistantText({ content }: { content: string }) {
  return <div className="assistant-answer"><Markdown skipHtml components={{ img: () => null, a: ({ href, children }) => <a href={href} target="_blank" rel="noopener noreferrer">{children}</a> }}>{content}</Markdown></div>
}

type Conversation = { messages: AssistantMessage[]; loading: boolean; error: string; pending: string }
type ShipmentReference = { shipmentId?: string; unknownId?: string }
const generalConversationKey = 'general'
const empty = (): Conversation => ({ messages: [], loading: false, error: '', pending: '' })
const shipmentConversationKey = (id: string) => `shipment:${id}`

function findShipmentReference(question: string, shipments: Shipment[], dataReady: boolean): ShipmentReference {
  const normalizedQuestion = question.toLowerCase()
  const match = [...shipments]
    .sort((a, b) => b.id.length - a.id.length)
    .find(shipment => normalizedQuestion.includes(shipment.id.toLowerCase()))
  if (match) return { shipmentId: match.id }

  const explicit = question.match(/\bshipment\s*(?:id|number|#)\s*[:#-]?\s*([a-z0-9][a-z0-9-]*)\b/i)
  const numbered = question.match(/\bshipment\s+([a-z0-9-]*\d[a-z0-9-]*)\b/i)
  const unknownId = explicit?.[1] ?? numbered?.[1]
  return dataReady && unknownId && /\d/.test(unknownId) ? { unknownId } : {}
}

export default function AssistantPanel({ shipmentId, shipments, shipmentDataReady, open, presentation, onOpen, onClose, explanation }: {
  shipmentId: string | null
  shipments: Shipment[]
  shipmentDataReady: boolean
  open: boolean
  presentation: 'floating' | 'docked'
  onOpen: () => void
  onClose: () => void
  explanation?: { shipmentId: string; nonce: number } | null
}) {
  const handledExplanation = useRef(0)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const messageEndRef = useRef<HTMLDivElement>(null)
  const [conversations, setConversations] = useState<Record<string, Conversation>>({})
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const [activeConversationKey, setActiveConversationKey] = useState(shipmentId ? shipmentConversationKey(shipmentId) : generalConversationKey)
  const conversation = conversations[activeConversationKey] ?? empty()
  const draft = drafts[activeConversationKey] ?? ''
  const update = (key: string, fn: (previous: Conversation) => Conversation) => setConversations(current => ({ ...current, [key]: fn(current[key] ?? empty()) }))

  useEffect(() => {
    setActiveConversationKey(shipmentId ? shipmentConversationKey(shipmentId) : generalConversationKey)
  }, [shipmentId])

  useEffect(() => {
    if (open) inputRef.current?.focus({ preventScroll: true })
  }, [open])

  useEffect(() => {
    if (open) messageEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [conversation.messages, conversation.loading, conversation.error, open])

  async function send(question: string, retry = false, forcedShipmentId?: string) {
    const reference = forcedShipmentId ? { shipmentId: forcedShipmentId } : findShipmentReference(question, shipments, shipmentDataReady)
    const key = reference.shipmentId ? shipmentConversationKey(reference.shipmentId) : generalConversationKey
    const state = conversations[key] ?? empty()
    if (state.loading || !question.trim()) return

    setActiveConversationKey(key)
    setDrafts(current => ({ ...current, [activeConversationKey]: '' }))

    if (reference.unknownId) {
      update(key, previous => ({
        ...previous,
        messages: [
          ...previous.messages,
          { role: 'user', content: question },
          { role: 'assistant', content: `I couldn't find shipment ID ${reference.unknownId} in the current shipment list. Check the ID or ask a question about the available shipments.` },
        ],
        pending: '',
        error: '',
      }))
      return
    }

    const prior = retry ? state.messages.slice(0, -1) : state.messages
    update(key, previous => ({
      ...previous,
      messages: retry ? previous.messages : [...previous.messages, { role: 'user', content: question }],
      pending: question,
      loading: true,
      error: '',
    }))

    try {
      const answer = reference.shipmentId
        ? await askShipmentAssistant(reference.shipmentId, question, prior)
        : await askGeneralAssistant(question, prior)
      update(key, previous => ({ ...previous, messages: [...previous.messages, { role: 'assistant', content: answer }], pending: '', loading: false }))
    } catch {
      update(key, previous => ({ ...previous, loading: false, error: 'The assistant is unavailable. Check backend configuration and model access, then retry.' }))
    }
  }

  useEffect(() => {
    if (!explanation || explanation.nonce === handledExplanation.current || explanation.shipmentId !== shipmentId) return
    const state = conversations[shipmentConversationKey(explanation.shipmentId)] ?? empty()
    if (state.loading || state.error) return
    handledExplanation.current = explanation.nonce
    void send('Explain the retrieved weather and traffic evidence and both backend ETA assessments, including their limitations.', false, explanation.shipmentId)
  })

  const suggestions = [
    { icon: 'message', prompt: 'Which shipments are delayed?' },
    { icon: 'sparkle', prompt: 'How many shipments are active?' },
    { icon: 'package', prompt: 'Show shipments by transportation mode.' },
  ]
  const activeShipmentId = activeConversationKey.startsWith('shipment:') ? activeConversationKey.slice('shipment:'.length) : undefined

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void send(draft.trim())
  }

  return <>
    <aside id="assistant-panel" className={`assistant-panel${presentation === 'docked' ? ' assistant-panel-docked' : ''}`} aria-labelledby="assistant-title" aria-hidden={!open} hidden={!open} role="dialog">
      <div className="assistant-heading">
        <span className="assistant-heading-mark"><Sparkles aria-hidden="true" /></span>
        <div className="assistant-heading-copy">
          <h2 id="assistant-title">SBD AI Assistant</h2>
          <p>Shipment-specific assistance</p>
        </div>
        <button type="button" onClick={onClose} aria-label="Close assistant"><X aria-hidden="true" /></button>
      </div>

      <div className="assistant-conversation" aria-live="polite">
        {conversation.messages.length === 0 ? (
          <section className="assistant-welcome" aria-labelledby="assistant-welcome-title">
            <span className="assistant-welcome-mark"><Sparkles aria-hidden="true" /></span>
            <h3 id="assistant-welcome-title">How can I help you with your shipments?</h3>
            <p className="assistant-welcome-description">Ask about shipment status, delays, counts, or transportation modes.</p>
            <div className="assistant-suggestions" role="group" aria-label="Suggested questions">
              {suggestions.map(({ icon, prompt }) => <button
                type="button"
                className="assistant-suggestion"
                key={prompt}
                onClick={() => {
                  setDrafts(current => ({ ...current, [activeConversationKey]: prompt }))
                  inputRef.current?.focus()
                }}
              >
                <span className="assistant-suggestion-icon"><Icon name={icon} /></span>
                <span>{prompt}</span>
                <Icon name="arrow" className="assistant-suggestion-arrow" />
              </button>)}
            </div>
          </section>
        ) : (
          <div className="assistant-messages" role="log" aria-label="Assistant conversation">
            {conversation.messages.map((message, index) => <article className={`assistant-message ${message.role === 'user' ? 'from-user' : 'from-assistant'}`} key={index}>
              <span className="assistant-message-avatar" aria-hidden="true">{message.role === 'user' ? 'You' : <Sparkles />}</span>
              <div className="assistant-message-content">
                <strong>{message.role === 'user' ? 'You' : 'SBD AI Assistant'}</strong>
                {message.role === 'assistant' ? <AssistantText content={message.content} /> : <p className="assistant-answer">{message.content}</p>}
              </div>
            </article>)}
            {conversation.loading && <p className="assistant-status" role="status"><span className="assistant-loading-dot" />Preparing response…</p>}
            {conversation.error && <div className="assistant-message assistant-error" role="alert">
              <span className="assistant-message-avatar" aria-hidden="true"><Sparkles /></span>
              <div className="assistant-message-content">
                <strong>SBD AI Assistant</strong>
                <p>{conversation.error}</p>
                <button type="button" onClick={() => void send(conversation.pending, true, activeShipmentId)}>Retry</button>
              </div>
            </div>}
            <div ref={messageEndRef} />
          </div>
        )}
      </div>

      <form className="assistant-input" onSubmit={submit}>
        <label className="sr-only" htmlFor="assistant-question">Ask a shipment question</label>
        <textarea
          ref={inputRef}
          id="assistant-question"
          placeholder="Ask a shipment question..."
          maxLength={4000}
          rows={2}
          value={draft}
          onChange={event => setDrafts(current => ({ ...current, [activeConversationKey]: event.target.value }))}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault()
              void send(draft.trim())
            }
          }}
        />
        <div className="assistant-input-footer">
          <span>Answers use the current shipment list and available details</span>
          <button type="submit" aria-label="Send message" disabled={!draft.trim() || conversation.loading}><Send aria-hidden="true" /></button>
        </div>
      </form>
    </aside>
    {!open && <button type="button" className="assistant-fab" onClick={onOpen} aria-label="Open SBD AI Assistant" aria-expanded={false} aria-controls="assistant-panel">
      <Sparkles aria-hidden="true" />
    </button>}
  </>
}
