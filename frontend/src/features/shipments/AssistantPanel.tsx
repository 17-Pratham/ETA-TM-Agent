import { useEffect, useRef, useState } from 'react'
import Icon from './Icon'
import Markdown from 'react-markdown'
import { askShipmentAssistant, type AssistantMessage } from './assistantService'

export function AssistantText({ content }: { content: string }) {
  return <div className="assistant-answer"><Markdown skipHtml components={{ img: () => null, a: ({ href, children }) => <a href={href} target="_blank" rel="noopener noreferrer">{children}</a> }}>{content}</Markdown></div>
}

type Conversation = { messages: AssistantMessage[]; loading: boolean; error: string; pending: string }
const empty = (): Conversation => ({ messages: [], loading: false, error: '', pending: '' })

export default function AssistantPanel({ shipmentId, open, onClose, explanation, diagnosticContext }: { shipmentId: string | null; open: boolean; onClose: () => void; explanation?: { shipmentId: string; nonce: number } | null; diagnosticContext?: string }) {
  const handledExplanation = useRef(0)
  const handledDiagnostic = useRef('')
  const [conversations, setConversations] = useState<Record<string, Conversation>>({})
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const conversation = shipmentId ? conversations[shipmentId] ?? empty() : empty()
  const draft = shipmentId ? drafts[shipmentId] ?? '' : ''
  const update = (id: string, fn: (previous: Conversation) => Conversation) => setConversations(current => ({ ...current, [id]: fn(current[id] ?? empty()) }))

  async function send(id: string, question: string, retry = false) {
    const state = conversations[id] ?? empty()
    if (state.loading || !question.trim()) return
    const prior = retry ? state.messages.slice(0, -1) : state.messages
    update(id, previous => ({ ...previous, messages: retry ? previous.messages : [...previous.messages, { role: 'user', content: question }], pending: question, loading: true, error: '' }))
    setDrafts(current => ({ ...current, [id]: '' }))
    try {
      const answer = await askShipmentAssistant(id, question, prior)
      update(id, previous => ({ ...previous, messages: [...previous.messages, { role: 'assistant', content: answer }], pending: '', loading: false }))
    } catch {
      update(id, previous => ({ ...previous, loading: false, error: 'The assistant is unavailable. Check backend configuration and model access, then retry.' }))
    }
  }

  useEffect(() => {
    if (!explanation || explanation.nonce === handledExplanation.current || explanation.shipmentId !== shipmentId || conversation.loading || conversation.error) return
    handledExplanation.current = explanation.nonce
    void send(explanation.shipmentId, 'Explain the retrieved weather and traffic evidence and both backend ETA assessments, including their limitations.')
  })

  useEffect(() => {
    if (!shipmentId || !diagnosticContext || handledDiagnostic.current === `${shipmentId}:${diagnosticContext}`) return
    handledDiagnostic.current = `${shipmentId}:${diagnosticContext}`
    update(shipmentId, previous => ({
      ...previous,
      messages: previous.messages.some(message => message.content === diagnosticContext)
        ? previous.messages
        : [...previous.messages, { role: 'assistant', content: diagnosticContext }]
    }))
  }, [shipmentId, diagnosticContext])

  return <aside id="assistant-panel" className="assistant-panel floating-assistant" aria-labelledby="assistant-title" hidden={!open}>
    <div className="assistant-heading"><span className="assistant-avatar"><Icon name="sparkle" className="assistant-icon" /></span><div><h2 id="assistant-title">Inbound Assistant</h2><p><span className="online-dot" /> Online · {shipmentId ? `Shipment ${shipmentId}` : 'Select a shipment'}</p></div><div className="assistant-window-actions"><button type="button" onClick={onClose} aria-label="Minimize assistant" title="Minimize">−</button><button type="button" onClick={onClose} aria-label="Close assistant" title="Close">×</button></div></div>
    <div className="assistant-conversation" aria-live="polite">{shipmentId ? <>{conversation.messages.length === 0 && <div className="assistant-message assistant-message-assistant"><p>Ask about the available shipment evidence. Responses depend on the configured Bedrock service.</p></div>}{conversation.messages.map((message, i) => <div className={`assistant-message ${message.role === 'user' ? 'assistant-message-user' : 'assistant-message-assistant'}`} key={i}><strong>{message.role === 'user' ? 'You' : 'Assistant'}</strong>{message.role === 'assistant' ? <AssistantText content={message.content} /> : <p className="assistant-answer">{message.content}</p>}</div>)}{conversation.loading && <div className="typing-indicator" role="status" aria-label="Assistant is typing"><i /><i /><i /></div>}{conversation.error && <div className="assistant-message" role="alert"><p>{conversation.error}</p><button type="button" onClick={() => send(shipmentId, conversation.pending, true)}>Retry</button></div>}</> : <div className="assistant-message assistant-message-assistant"><p>Open a shipment to use the assistant.</p></div>}</div>
    <form className="assistant-input" onSubmit={event => { event.preventDefault(); if (shipmentId) void send(shipmentId, draft.trim()) }}><label htmlFor="assistant-question">Ask about this shipment</label><input id="assistant-question" placeholder="Ask about your shipment..." maxLength={4000} value={draft} disabled={!shipmentId || conversation.loading || !!conversation.error} onChange={event => { if (shipmentId) setDrafts(current => ({ ...current, [shipmentId]: event.target.value })) }} /><button type="submit" disabled={!shipmentId || conversation.loading || !!conversation.error || !draft.trim()}>Send</button></form>
  </aside>
}
