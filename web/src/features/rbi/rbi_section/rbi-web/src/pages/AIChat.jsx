import { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Send, Bot, User, AlertTriangle } from 'lucide-react';
import api from '../api';

const SUGGESTIONS = [
  'Which bank has the highest mule concentration?',
  'Summarize the top 3 laundering patterns detected.',
  'What is the current system risk index?',
  'How many STRs have been filed this month?',
];

export default function AIChat() {
  const [messages, setMessages] = useState([
    { role: 'assistant', content: 'Hello, Nodal Officer. I have access to live data from all 5 participating banks. Ask me anything about mule detection, compliance status, or system health.' }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const send = async (text) => {
    const question = (text || input).trim();
    if (!question) return;
    setInput('');
    setMessages(m => [...m, { role: 'user', content: question }]);
    setLoading(true);
    try {
      const res = await api.post('/rbi/ai/chat', { question });
      setMessages(m => [...m, { role: 'assistant', content: res.data.answer }]);
    } catch (e) {
      const msg = e.response?.status === 503
        ? '⚠ AI service is temporarily unavailable. Please try again shortly.'
        : `⚠ Error: ${e.response?.data?.error || e.message}`;
      setMessages(m => [...m, { role: 'assistant', content: msg, isError: true }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 160px)' }}>
      <div style={{ marginBottom: 20 }}>
        <h1 style={{ fontSize: 28, fontWeight: 900 }}>AI Analyst</h1>
        <p style={{ color: 'var(--text-secondary)' }}>RBI-level intelligence powered by live bank data and Groq AI.</p>
      </div>

      {/* Message thread */}
      <div className="glass-card" style={{ flex: 1, overflowY: 'auto', padding: 24, display: 'flex', flexDirection: 'column', gap: 16, marginBottom: 16 }}>
        {messages.map((msg, i) => (
          <div key={i} style={{ display: 'flex', gap: 12, alignItems: 'flex-start', flexDirection: msg.role === 'user' ? 'row-reverse' : 'row' }}>
            <div style={{
              width: 32, height: 32, borderRadius: '50%', flexShrink: 0,
              background: msg.role === 'user' ? 'rgba(212,175,55,0.2)' : 'rgba(255,255,255,0.05)',
              display: 'flex', alignItems: 'center', justifyContent: 'center'
            }}>
              {msg.role === 'user' ? <User size={16} color="var(--primary)" /> : <Bot size={16} color="var(--text-secondary)" />}
            </div>
            <div style={{
              maxWidth: '75%', padding: '12px 16px', borderRadius: 12,
              background: msg.role === 'user' ? 'rgba(212,175,55,0.1)' : 'rgba(255,255,255,0.04)',
              border: `1px solid ${msg.role === 'user' ? 'var(--border)' : 'rgba(255,255,255,0.05)'}`,
              fontSize: 14, lineHeight: 1.6,
              color: msg.isError ? 'var(--warning)' : 'var(--text-main)'
            }}>
              {msg.content}
            </div>
          </div>
        ))}

        {loading && (
          <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
            <div style={{ width: 32, height: 32, borderRadius: '50%', background: 'rgba(255,255,255,0.05)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Bot size={16} color="var(--text-secondary)" />
            </div>
            <div style={{ padding: '12px 16px', borderRadius: 12, background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.05)' }}>
              <div style={{ display: 'flex', gap: 4 }}>
                {[0, 1, 2].map(i => (
                  <div key={i} style={{
                    width: 6, height: 6, borderRadius: '50%', background: 'var(--primary)',
                    animation: `pulse 1.2s ease-in-out ${i * 0.2}s infinite`
                  }} />
                ))}
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Suggestions */}
      {messages.length === 1 && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 12 }}>
          {SUGGESTIONS.map(s => (
            <button key={s} onClick={() => send(s)}
              style={{ padding: '6px 12px', borderRadius: 20, background: 'rgba(212,175,55,0.08)', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontSize: 12, cursor: 'pointer' }}>
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div style={{ display: 'flex', gap: 12 }}>
        <input
          style={{ flex: 1, background: 'rgba(255,255,255,0.04)', border: '1px solid var(--border)', padding: '12px 16px', borderRadius: 8, color: '#fff', fontSize: 14 }}
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && !e.shiftKey && send()}
          placeholder="Ask about mule patterns, compliance, or system health..."
          disabled={loading}
        />
        <button className="btn btn-primary" onClick={() => send()} disabled={!input.trim() || loading}>
          <Send size={16} />
        </button>
      </div>

      <style>{`
        @keyframes pulse {
          0%, 100% { opacity: 0.3; transform: scale(0.8); }
          50% { opacity: 1; transform: scale(1.2); }
        }
      `}</style>
    </motion.div>
  );
}
