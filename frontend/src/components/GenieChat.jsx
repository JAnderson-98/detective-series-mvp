import { useState, useEffect, useRef } from 'react'
import { api } from '../utils/api'
import { SparklesIcon } from './icons'

export default function GenieChat({ caseId }) {
  const [messages, setMessages] = useState([
    { from: 'genie', type: 'text', text: "Hey there, detective! I'm Genie, your AI partner powered by Databricks. Ask me anything about the case \u2014 I can query the evidence tables directly and show you the results. What would you like to investigate?" }
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [conversationId, setConversationId] = useState(null)
  const messagesEnd = useRef(null)

  useEffect(() => {
    messagesEnd.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const sendMessage = async () => {
    if (!input.trim() || loading) return
    const userMsg = input.trim()
    setMessages(prev => [...prev, { from: 'user', type: 'text', text: userMsg }])
    setInput('')
    setLoading(true)

    try {
      const data = await api('/genie', {
        method: 'POST',
        body: JSON.stringify({ question: userMsg, conversation_id: conversationId, case_id: caseId })
      })

      if (data.conversation_id) setConversationId(data.conversation_id)

      const newMessages = []

      if (data.query) {
        newMessages.push({
          from: 'genie',
          type: 'query',
          description: data.query_description,
          query: data.query,
          queryResult: data.query_result,
        })
      }

      if (data.text) {
        newMessages.push({ from: 'genie', type: 'text', text: data.text })
      }

      if (data.error && !data.text && !data.query) {
        newMessages.push({ from: 'genie', type: 'text', text: `I couldn't complete that analysis: ${data.error}` })
      }

      if (data.suggested_questions && data.suggested_questions.length > 0) {
        newMessages.push({ from: 'genie', type: 'suggestions', questions: data.suggested_questions })
      }

      if (newMessages.length === 0) {
        newMessages.push({ from: 'genie', type: 'text', text: "I processed your request but didn't get a clear result. Try rephrasing your question." })
      }

      setMessages(prev => [...prev, ...newMessages])
    } catch (err) {
      const friendly =
        err?.detail?.response ||
        err?.response ||
        "Hmm, I'm having trouble right now. Try asking me again."
      setMessages(prev => [...prev, { from: 'genie', type: 'text', text: friendly }])
    }
    setLoading(false)
  }

  const askSuggested = (q) => {
    setInput(q)
  }

  const renderMessage = (m, i) => {
    if (m.type === 'query') {
      return (
        <div key={i} className="genie-message from-genie genie-query-msg">
          {m.description && <div className="genie-query-desc">{m.description}</div>}
          <pre className="genie-sql">{m.query}</pre>
          {m.queryResult && m.queryResult.rows && m.queryResult.rows.length > 0 && (
            <>
              <div className="genie-results">
                <div className="results-header">
                  <span>Query Results</span>
                  <span>{m.queryResult.rows.length} row{m.queryResult.rows.length !== 1 ? 's' : ''}</span>
                </div>
                <div className="results-table-wrapper" style={{ maxHeight: 200 }}>
                  <table className="results-table">
                    <thead>
                      <tr>{m.queryResult.columns.map(c => <th key={c}>{c}</th>)}</tr>
                    </thead>
                    <tbody>
                      {m.queryResult.rows.map((row, ri) => (
                        <tr key={ri}>{m.queryResult.columns.map(c => <td key={c}>{row[c]}</td>)}</tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      )
    }

    if (m.type === 'suggestions') {
      return (
        <div key={i} className="genie-message from-genie genie-suggestions">
          <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 6 }}>Suggested follow-ups:</div>
          {m.questions.map((q, qi) => (
            <button key={qi} className="genie-suggestion-btn" onClick={() => askSuggested(q)}>{q}</button>
          ))}
        </div>
      )
    }

    const formatText = (text) => {
      if (!text) return null
      const parts = text.split(/```([\s\S]*?)```/)
      return parts.map((part, pi) => {
        if (pi % 2 === 1) return <pre key={pi}>{part.trim()}</pre>
        const boldParts = part.split(/\*\*([^*]+)\*\*/)
        return <span key={pi}>{boldParts.map((p, bi) =>
          bi % 2 === 1 ? <strong key={bi}>{p}</strong> : p
        )}</span>
      })
    }

    return (
      <div key={i} className={`genie-message from-${m.from}`}>
        {formatText(m.text)}
      </div>
    )
  }

  return (
    <div className="genie-section">
      <div className="genie-header">
        <div className="genie-avatar"><SparklesIcon size={18} color="white" /></div>
        <div>
          <div style={{ fontWeight: 600, fontSize: 15 }}>Genie</div>
          <div style={{ fontSize: 11, opacity: 0.8 }}>AI/BI Investigation Partner</div>
        </div>
      </div>
      <div className="genie-chat">
        <div className="genie-messages">
          {messages.map((m, i) => renderMessage(m, i))}
          {loading && (
            <div className="genie-message from-genie" style={{ opacity: 0.6 }}>
              <em>Genie is querying the evidence...</em>
            </div>
          )}
          <div ref={messagesEnd} />
        </div>
        <div className="genie-input-row">
          <input
            className="genie-input"
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && sendMessage()}
            placeholder="Ask Genie to investigate..."
            disabled={loading}
          />
          <button className="btn btn-primary" onClick={sendMessage} disabled={loading || !input.trim()}>
            Ask
          </button>
        </div>
      </div>
    </div>
  )
}
