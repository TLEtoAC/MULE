import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Send, Bot, User, Sparkles, AlertCircle, RefreshCw, Copy, Check } from 'lucide-react';
import api from '../api';

const SUGGESTIONS = [
  'How many mule accounts are flagged?',
  'What is the total suspicious transaction volume?',
  'Which accounts have the highest risk scores?',
  'Summarize the current alert status',
  'What are the most common fraud typologies?',
  'How many open cases need review?',
];

function MessageBubble({ msg, index }) {
  const [copied, setCopied] = useState(false);
  const isUser = msg.role === 'user';
  const isError = msg.isError;

  const copy = () => {
    navigator.clipboard.writeText(msg.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      style={{ display: 'flex', gap: 10, justifyContent: isUser ? 'flex-end' : 'flex-start', marginBottom: 14 }}
    >
      {!isUser && (
        <div style={{
          width: 34, height: 34, borderRadius: 10, flexShrink: 0,
          background: isError ? 'rgba(239,68,68,0.15)' : 'rgba(99,102,241,0.15)',
          border: `1px solid ${isError ? 'rgba(239,68,68,0.25)' : 'rgba(99,102,241,0.25)'}`,
          display: 'flex', alignItems: 'center', justifyContent: 'center'
        }}>
          {isError ? <AlertCircle size={16} color="var(--danger)" /> : <Bot size={16} color="var(--accent)" />}
        </div>
      )}

      <div style={{ maxWidth: '72%', position: 'relative' }}>
        <div style={{
          padding: '12px 16px',
          borderRadius: isUser ? '16px 16px 4px 16px' : '4px 16px 16px 16px',
          background: isUser
            ? 'linear-gradient(135deg, var(--accent), #5558e6)'
            : isError
              ? 'rgba(239,68,68,0.08)'
              : 'rgba(255,255,255,0.04)',
          border: isUser ? 'none' : `1px solid ${isError ? 'rgba(239,68,68,0.2)' : 'var(--border)'}`,
          color: isUser ? 'white' : isError ? '#fca5a5' : 'var(--text-primary)',
          fontSize: 13.5, lineHeight: 1.65, whiteSpace: 'pre-wrap',
          boxShadow: isUser ? '0 4px 20px rgba(99,102,241,0.3)' : 'none'
        }}>
          {msg.content}
        </div>

        {!isUser && !isError && (
          <motion.button
            initial={{ opacity: 0 }} whileHover={{ opacity: 1 }}
            onClick={copy}
            style={{
              position: 'absolute', top: 8, right: -32,
              background: 'none', border: 'none', cursor: 'pointer',
              color: 'var(--text-muted)', padding: 4
            }}
          >
            {copied ? <Check size={13} color="var(--success)" /> : <Copy size={13} />}
          </motion.button>
        )}

        <div style={{ fontSize: 10, color: 'var(--text-muted)', marginTop: 4, textAlign: isUser ? 'right' : 'left' }}>
          {msg.time}
        </div>
      </div>

      {isUser && (
        <div style={{
          width: 34, height: 34, borderRadius: 10, flexShrink: 0,
          background: 'rgba(99,102,241,0.2)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 14, fontWeight: 700, color: 'var(--accent-light)'
        }}>
          {JSON.parse(localStorage.getItem('bank_user') || '{}').name?.[0] || 'U'}
        </div>
      )}
    </motion.div>
  );
}

function TypingIndicator() {
  return (
    <div style={{ display: 'flex', gap: 10, marginBottom: 14 }}>
      <div style={{
        width: 34, height: 34, borderRadius: 10,
        background: 'rgba(99,102,241,0.15)',
        border: '1px solid rgba(99,102,241,0.25)',
        display: 'flex', alignItems: 'center', justifyContent: 'center'
      }}>
        <Bot size={16} color="var(--accent)" />
      </div>
      <div style={{
        padding: '14px 18px',
        background: 'rgba(255,255,255,0.04)',
        border: '1px solid var(--border)',
        borderRadius: '4px 16px 16px 16px',
        display: 'flex', gap: 5, alignItems: 'center'
      }}>
        {[0, 1, 2].map(i => (
          <motion.div
            key={i}
            animate={{ y: [0, -5, 0] }}
            transition={{ repeat: Infinity, duration: 0.8, delay: i * 0.15 }}
            style={{ width: 7, height: 7, borderRadius: '50%', background: 'var(--accent)' }}
          />
        ))}
      </div>
    </div>
  );
}

export default function AIChat() {
  const [messages, setMessages] = useState([{
    role: 'assistant',
    content: "Hello! I'm your AI AML assistant powered by Groq. I can help you analyze mule accounts, risk trends, transaction patterns, and compliance questions.\n\n⚠️ Note: If you see API errors, please update your GROQ_API_KEY in backend/.env with a valid key from console.groq.com",
    time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
  }]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const send = async (question) => {
    const q = (question || input).trim();
    if (!q || loading) return;
    setInput('');

    const userMsg = { role: 'user', content: q, time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }) };
    setMessages(prev => [...prev, userMsg]);
    setLoading(true);

    try {
      const { data } = await api.post('/ai/chat', { question: q });
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.answer,
        time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
      }]);
    } catch (err) {
      const errMsg = err.response?.data?.error || err.message || 'Unknown error';
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `⚠️ AI service error: ${errMsg}\n\nPlease check your GROQ_API_KEY at console.groq.com and update bank_section/backend/.env`,
        isError: true,
        time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
      }]);
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  };

  const clearChat = () => {
    setMessages([{
      role: 'assistant',
      content: "Chat cleared. How can I help you analyze your bank's AML data?",
      time: new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
    }]);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 120px)' }}>
      <div className="page-header">
        <div>
          <h1>AI Assistant</h1>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4, display: 'flex', alignItems: 'center', gap: 6 }}>
            <Sparkles size={12} color="var(--accent)" />
            Powered by Groq LLM · Context-aware AML analysis
          </div>
        </div>
        <button className="btn btn-ghost btn-sm" onClick={clearChat}>
          <RefreshCw size={13} /> Clear chat
        </button>
      </div>

      <div className="glass-card" style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', padding: 0 }}>
        {/* Messages */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '20px 24px' }}>
          {messages.map((m, i) => <MessageBubble key={i} msg={m} index={i} />)}
          {loading && <TypingIndicator />}
          <div ref={bottomRef} />
        </div>

        {/* Suggestions */}
        {messages.length <= 1 && (
          <div style={{ padding: '0 24px 12px', borderTop: '1px solid var(--border)' }}>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 8, marginTop: 12, fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.5px' }}>Suggested questions</div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {SUGGESTIONS.map((s, i) => (
                <motion.button
                  key={i}
                  whileHover={{ scale: 1.02, borderColor: 'var(--accent)' }}
                  whileTap={{ scale: 0.98 }}
                  onClick={() => send(s)}
                  style={{
                    background: 'var(--bg-glass)', border: '1px solid var(--border)',
                    borderRadius: 8, padding: '6px 12px', fontSize: 12,
                    color: 'var(--text-secondary)', cursor: 'pointer',
                    transition: 'all 0.2s', fontFamily: 'Inter, sans-serif'
                  }}
                >
                  {s}
                </motion.button>
              ))}
            </div>
          </div>
        )}

        {/* Input */}
        <div style={{ padding: '14px 20px', borderTop: '1px solid var(--border)', display: 'flex', gap: 10 }}>
          <input
            ref={inputRef}
            className="input"
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
            placeholder="Ask about mule accounts, risk trends, compliance..."
            style={{ flex: 1 }}
            disabled={loading}
          />
          <motion.button
            whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            className="btn btn-primary"
            onClick={() => send()}
            disabled={loading || !input.trim()}
            style={{ padding: '10px 16px' }}
          >
            {loading ? <motion.span animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 0.8 }}><RefreshCw size={16} /></motion.span> : <Send size={16} />}
          </motion.button>
        </div>
      </div>
    </div>
  );
}
