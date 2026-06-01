'use client'

import { useEffect, useRef, useState } from 'react'
import { Database, Send, X } from 'lucide-react'

const API = 'http://localhost:8000'
const AGENT_ID = 'chat-with-memory'

// ── Session identity ──────────────────────────────────────────────────────────

function getOrCreateUserId() {
  if (typeof window === 'undefined') return 'demo-user-001'
  let id = localStorage.getItem('demo-user-id')
  if (!id) {
    id = 'user-' + Math.random().toString(36).slice(2, 10)
    localStorage.setItem('demo-user-id', id)
  }
  return id
}

function newSessionId() {
  return 'session-' + Math.random().toString(36).slice(2, 10)
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function blockPreview(block) {
  const msg = block.message
  if (msg?.user_content || msg?.assistant_content) {
    return { you: msg.user_content || '—', agent: msg.assistant_content || '—' }
  }
  if (block.fact) return { you: block.fact, agent: null }
  if (block.summary) return { you: block.summary, agent: null }
  return { you: '(no content)', agent: null }
}

// ── Sub-components ────────────────────────────────────────────────────────────

function Header({ activeTab, onTabChange }) {
  return (
    <header className="h-16 border-b border-[var(--border)] bg-white/90 backdrop-blur-md flex items-center px-6 gap-6 shrink-0 z-20">
      <div className="flex items-center gap-2.5">
        <div className="w-8 h-8 bg-[var(--accent)] rounded-lg flex items-center justify-center text-white font-black text-sm">
          M
        </div>
        <div className="leading-tight">
          <div className="text-sm font-bold text-gray-900">AgentMem</div>
          <div className="text-[10px] text-gray-400 font-medium">by Couchbase</div>
        </div>
      </div>

      <nav className="flex gap-1">
        {[
          { id: 'no-memory', label: 'Chat — No Memory' },
          { id: 'with-memory', label: 'Chat — With Memory' },
        ].map(({ id, label }) => (
          <button
            key={id}
            onClick={() => onTabChange(id)}
            className={[
              'px-4 py-1.5 rounded-lg text-sm font-semibold transition-all',
              activeTab === id
                ? 'bg-[var(--accent)] text-white shadow-sm'
                : 'text-gray-500 hover:text-gray-800 hover:bg-gray-100',
            ].join(' ')}
          >
            {label}
          </button>
        ))}
      </nav>

      {activeTab === 'with-memory' && (
        <div className="ml-auto flex items-center gap-2 text-[11px] text-gray-400 font-mono">
          <span className="text-gray-300">user:</span>
          <span id="user-id-display" />
        </div>
      )}
    </header>
  )
}

function MessageBubble({ msg }) {
  if (msg.role === 'system') {
    return (
      <div className="flex justify-center my-1">
        <div className="text-[11px] text-[var(--accent)] bg-red-50 border border-red-100 px-3 py-1 rounded-full font-medium">
          {msg.content}
        </div>
      </div>
    )
  }
  const isUser = msg.role === 'user'
  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className={[
          'max-w-[72%] px-5 py-3 rounded-2xl text-sm leading-relaxed',
          isUser
            ? 'bg-[var(--accent)] text-white rounded-tr-sm'
            : 'bg-gray-100 text-gray-800 rounded-tl-sm',
        ].join(' ')}
      >
        {msg.content}
      </div>
    </div>
  )
}

function TypingIndicator() {
  return (
    <div className="flex justify-start">
      <div className="bg-gray-100 px-5 py-3 rounded-2xl rounded-tl-sm flex gap-1 items-center">
        {[0, 150, 300].map((delay) => (
          <span
            key={delay}
            className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce"
            style={{ animationDelay: `${delay}ms` }}
          />
        ))}
      </div>
    </div>
  )
}

function MemoryCard({ block, injected, onInject }) {
  const preview = blockPreview(block)
  return (
    <button
      onClick={() => onInject(block)}
      className={[
        'w-full text-left border rounded-xl p-3 text-[11px] transition-all',
        injected
          ? 'border-[var(--accent)] bg-red-50'
          : 'border-gray-200 bg-white hover:border-[var(--accent)]/40 hover:bg-gray-50',
      ].join(' ')}
    >
      <div className="flex justify-between items-start mb-1.5">
        <span className="font-mono text-gray-400 text-[10px] truncate max-w-[140px]">
          {block.block_id}
        </span>
        <span className="text-[10px] text-gray-400 font-medium ml-2 shrink-0">{AGENT_ID}</span>
      </div>
      <div className="space-y-0.5">
        <div className="text-gray-700">
          <span className="font-semibold">You:</span> {preview.you?.slice(0, 80)}
          {preview.you?.length > 80 ? '…' : ''}
        </div>
        {preview.agent && (
          <div className="text-gray-500">
            <span className="font-semibold">Agent:</span> {preview.agent?.slice(0, 80)}
            {preview.agent?.length > 80 ? '…' : ''}
          </div>
        )}
      </div>
      {injected && (
        <div className="mt-1.5 text-[var(--accent)] font-semibold text-[10px]">
          In context for next message
        </div>
      )}
    </button>
  )
}

function MemoryPanel({ userId, sessionId, contextBlocks, onInject, onClearContext }) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState(null)
  const [searching, setSearching] = useState(false)

  async function handleSearch() {
    if (!query.trim()) return
    setSearching(true)
    try {
      const resp = await fetch(`${API}/api/memory/search`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId, session_id: sessionId, query }),
      })
      const data = await resp.json()
      setResults(data.memory_blocks ?? [])
    } catch {
      setResults([])
    } finally {
      setSearching(false)
    }
  }

  const injectedIds = new Set(contextBlocks.map((b) => b.block_id))

  return (
    <div className="w-72 border-l border-[var(--border)] bg-[#F9FAFB] flex flex-col overflow-hidden shrink-0">
      <div className="p-4 border-b border-[var(--border)]">
        <div className="flex items-center gap-2 mb-4">
          <div className="w-7 h-7 bg-red-50 rounded-lg flex items-center justify-center">
            <Database size={14} className="text-[var(--accent)]" />
          </div>
          <div>
            <div className="text-xs font-bold text-gray-700">Memory</div>
            <div className="text-[10px] text-gray-400">Fetch and inject blocks into context</div>
          </div>
        </div>

        <div className="space-y-2">
          <div>
            <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-1">
              Semantic Search
            </div>
            <input
              className="input-base w-full text-xs py-2"
              placeholder="e.g. peanut allergy, Andy, hiking"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
            />
          </div>
          <div className="flex items-center gap-1.5 text-[10px] text-gray-400">
            <input type="checkbox" checked readOnly className="accent-[var(--accent)]" />
            <span>Cross-session recall</span>
          </div>
          <button
            onClick={handleSearch}
            disabled={searching || !query.trim()}
            className="btn-primary w-full text-xs py-2 disabled:opacity-40"
          >
            {searching ? 'Searching…' : 'Search Memory'}
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {results === null && (
          <div className="text-center py-8 text-[11px] text-gray-400">
            Search to find past memory blocks
          </div>
        )}

        {results !== null && results.length === 0 && (
          <div className="text-center py-8 border-2 border-dashed border-gray-200 rounded-xl">
            <div className="text-[11px] text-gray-400 font-medium">
              No memory blocks found
            </div>
            <div className="text-[10px] text-gray-300 mt-1">
              Start a conversation first
            </div>
          </div>
        )}

        {results !== null && results.length > 0 && (
          <>
            <div className="flex items-center justify-between">
              <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider">
                Results ({results.length})
              </div>
              <div className="text-[10px] text-gray-400">— click to add to context</div>
            </div>
            {results.map((block) => (
              <MemoryCard
                key={block.block_id}
                block={block}
                injected={injectedIds.has(block.block_id)}
                onInject={onInject}
              />
            ))}
          </>
        )}

        {contextBlocks.length > 0 && (
          <div className="pt-3 border-t border-gray-200">
            <div className="text-[10px] font-bold text-gray-400 uppercase tracking-wider mb-2">
              Active Context ({contextBlocks.length})
            </div>
            <div className="bg-red-50 border border-red-100 rounded-xl p-3 text-[11px] text-[var(--accent)] font-medium mb-2">
              These blocks will be injected with your next message.
            </div>
            <button
              onClick={onClearContext}
              className="w-full text-xs text-gray-500 border border-gray-200 rounded-lg py-1.5 hover:bg-gray-100 transition-all"
            >
              Clear Context
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

function ContextBanner({ count, onDismiss }) {
  if (count === 0) return null
  return (
    <div className="mx-6 mb-2 flex items-center justify-between bg-red-50 border border-red-200 rounded-xl px-4 py-2">
      <span className="text-[12px] text-[var(--accent)] font-semibold">
        {count} memory block{count !== 1 ? 's' : ''} in context
      </span>
      <button onClick={onDismiss} className="text-[var(--accent)] hover:opacity-70">
        <X size={14} />
      </button>
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function Page() {
  const [activeTab, setActiveTab] = useState('no-memory')
  const [noMemMsgs, setNoMemMsgs] = useState([])
  const [withMemMsgs, setWithMemMsgs] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [memPanelOpen, setMemPanelOpen] = useState(false)
  const [contextBlocks, setContextBlocks] = useState([])
  const [userId] = useState(getOrCreateUserId)
  const [sessionId] = useState(newSessionId)
  const bottomRef = useRef(null)

  const isWithMemory = activeTab === 'with-memory'
  const messages = isWithMemory ? withMemMsgs : noMemMsgs
  const setMessages = isWithMemory ? setWithMemMsgs : setNoMemMsgs

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [noMemMsgs, withMemMsgs, loading])

  useEffect(() => {
    const el = document.getElementById('user-id-display')
    if (el) el.textContent = userId
  }, [userId, activeTab])

  function handleTabChange(tab) {
    setActiveTab(tab)
    setInput('')
    if (tab !== 'with-memory') setMemPanelOpen(false)
  }

  async function handleSend() {
    if (!input.trim() || loading) return
    const text = input.trim()
    setInput('')
    setMessages((prev) => [...prev, { role: 'user', content: text }])
    setLoading(true)

    try {
      if (!isWithMemory) {
        const resp = await fetch(`${API}/api/chat/no-memory`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: text }),
        })
        const data = await resp.json()
        setMessages((prev) => [...prev, { role: 'assistant', content: data.reply }])
      } else {
        const blockIds = contextBlocks.map((b) => b.block_id)
        const resp = await fetch(`${API}/api/chat/with-memory`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            user_id: userId,
            session_id: sessionId,
            message: text,
            injected_block_ids: blockIds,
          }),
        })
        const data = await resp.json()

        if (data.recalled_blocks?.length > 0) {
          setWithMemMsgs((prev) => [
            ...prev,
            {
              role: 'system',
              content: `Found ${data.recalled_blocks.length} memory block(s) — agent: ${AGENT_ID}`,
            },
          ])
        }

        setWithMemMsgs((prev) => [...prev, { role: 'assistant', content: data.reply }])
        setContextBlocks([])
      }
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: 'system', content: 'Error communicating with backend.' },
      ])
    } finally {
      setLoading(false)
    }
  }

  function handleInject(block) {
    setContextBlocks((prev) =>
      prev.some((b) => b.block_id === block.block_id) ? prev : [...prev, block]
    )
  }

  return (
    <div className="flex flex-col h-screen overflow-hidden">
      <Header activeTab={activeTab} onTabChange={handleTabChange} />

      <div className="flex flex-1 overflow-hidden">
        {/* Chat area */}
        <div className="flex-1 flex flex-col overflow-hidden">

          {/* Messages */}
          <div className="flex-1 overflow-y-auto px-6 py-6 space-y-4">
            {messages.length === 0 && (
              <div className="h-full flex flex-col items-center justify-center text-center space-y-3">
                <div className="w-16 h-16 bg-red-50 rounded-2xl flex items-center justify-center text-[var(--accent)]">
                  <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                  </svg>
                </div>
                <div>
                  <div className="font-bold text-gray-900">
                    {isWithMemory ? 'Chat — With Memory' : 'Chat — No Memory'}
                  </div>
                  <div className="text-sm text-gray-400 mt-1">
                    {isWithMemory
                      ? 'Start a conversation. Memory is stored and recalled automatically.'
                      : 'Start a conversation. Nothing is remembered between messages.'}
                  </div>
                </div>
                {isWithMemory && !memPanelOpen && (
                  <button
                    onClick={() => setMemPanelOpen(true)}
                    className="text-xs text-[var(--accent)] underline underline-offset-2 hover:opacity-70"
                  >
                    Open memory panel →
                  </button>
                )}
              </div>
            )}
            {messages.map((msg, i) => (
              <MessageBubble key={i} msg={msg} />
            ))}
            {loading && <TypingIndicator />}
            <div ref={bottomRef} />
          </div>

          {/* Context banner + input */}
          <div className="shrink-0 pb-6">
            {isWithMemory && (
              <ContextBanner
                count={contextBlocks.length}
                onDismiss={() => setContextBlocks([])}
              />
            )}
            <div className="px-6">
              <div className="flex gap-3 items-end">
                <input
                  className="input-base flex-1 py-3 text-sm"
                  placeholder={
                    isWithMemory
                      ? `Message ${AGENT_ID}… (Enter to send)`
                      : 'Message assistant… (Enter to send)'
                  }
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && handleSend()}
                />
                {isWithMemory && (
                  <button
                    onClick={() => setMemPanelOpen((o) => !o)}
                    className={[
                      'p-3 rounded-xl border transition-all',
                      memPanelOpen
                        ? 'bg-[var(--accent)] text-white border-[var(--accent)]'
                        : 'border-gray-200 text-gray-400 hover:border-[var(--accent)]/40',
                    ].join(' ')}
                    title="Toggle memory panel"
                  >
                    <Database size={18} />
                  </button>
                )}
                <button
                  onClick={handleSend}
                  disabled={loading || !input.trim()}
                  className="btn-primary p-3 rounded-xl disabled:opacity-40"
                >
                  <Send size={18} />
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Memory panel — With Memory tab only, toggled by Database button */}
        {isWithMemory && memPanelOpen && (
          <MemoryPanel
            userId={userId}
            sessionId={sessionId}
            contextBlocks={contextBlocks}
            onInject={handleInject}
            onClearContext={() => setContextBlocks([])}
          />
        )}
      </div>
    </div>
  )
}
