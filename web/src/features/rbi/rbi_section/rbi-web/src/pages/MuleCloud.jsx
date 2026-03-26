import { useState, useEffect, useRef } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { motion, AnimatePresence } from 'framer-motion';
import { Share2, Shield, AlertTriangle } from 'lucide-react';
import api from '../api';

export default function MuleCloud() {
  const fgRef = useRef();
  const [data, setData] = useState({ nodes: [], links: [] });
  const [selectedNode, setSelectedNode] = useState(null);
  const [crossBankCount, setCrossBankCount] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/network/cross-bank')
      .then(r => {
        setData(r.data);
        setCrossBankCount(r.data.summary?.cross_bank_link_count || 0);
      })
      .catch(e => console.error(e))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div style={{ position: 'relative', height: 'calc(100vh - 160px)', overflow: 'hidden' }} className="glass-card">
      <div style={{ position: 'absolute', top: 20, left: 20, zIndex: 10 }}>
        <h2 style={{ fontSize: 24, fontWeight: 900, marginBottom: 4 }}>System-Wide Mule Cloud</h2>
        <p style={{ color: 'var(--text-secondary)', fontSize: 13 }}>
          Detecting inter-bank hops and cross-entity laundering networks.
        </p>
        {!loading && crossBankCount === 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 8, color: 'var(--text-muted)', fontSize: 12 }}>
            <AlertTriangle size={14} /> No cross-bank links detected
          </div>
        )}
        {!loading && crossBankCount > 0 && (
          <div style={{ marginTop: 8, fontSize: 12 }}>
            <span className="badge badge-critical">{crossBankCount} cross-bank links</span>
          </div>
        )}
      </div>

      {/* Legend */}
      <div style={{ position: 'absolute', top: 20, right: selectedNode ? 340 : 20, zIndex: 10, display: 'flex', gap: 12 }}>
        {[
          { color: '#d4af37', label: 'High Risk' },
          { color: '#ef4444', label: 'Critical' },
          { color: '#ef4444', label: 'Cross-Bank Link', isLine: true },
        ].map(l => (
          <div key={l.label} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, color: 'var(--text-secondary)' }}>
            {l.isLine
              ? <div style={{ width: 20, height: 2, background: l.color }} />
              : <div style={{ width: 8, height: 8, borderRadius: '50%', background: l.color }} />
            }
            {l.label}
          </div>
        ))}
      </div>

      <AnimatePresence>
        {selectedNode && (
          <motion.div
            initial={{ x: 300 }} animate={{ x: 0 }} exit={{ x: 300 }}
            style={{
              position: 'absolute', right: 0, top: 0, bottom: 0, width: 320,
              background: 'rgba(6, 14, 27, 0.97)', borderLeft: '1px solid var(--border)',
              zIndex: 100, padding: 24, overflowY: 'auto'
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 20 }}>
              <div style={{ background: 'var(--primary)', padding: 8, borderRadius: 8, color: '#000' }}>
                <Shield size={20} />
              </div>
              <button onClick={() => setSelectedNode(null)} className="btn btn-ghost btn-sm">Close</button>
            </div>
            <h3 style={{ fontSize: 18, marginBottom: 8 }}>{selectedNode.name}</h3>
            <div className="badge badge-gold" style={{ marginBottom: 20 }}>{selectedNode.bank?.toUpperCase()} NODE</div>
            <div style={{ display: 'grid', gap: 16 }}>
              <div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Node ID</div>
                <div style={{ fontFamily: 'monospace', fontSize: 12 }}>{selectedNode.id}</div>
              </div>
              <div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Risk Score</div>
                <div style={{ fontSize: 16, fontWeight: 700, color: selectedNode.color || 'var(--primary)' }}>
                  {selectedNode.val ? (selectedNode.val / 5).toFixed(2) : 'N/A'}
                </div>
              </div>
              <div className="glass-card" style={{ padding: 12, background: 'rgba(255,255,255,0.03)' }}>
                <div style={{ fontSize: 11, color: 'var(--primary)', marginBottom: 4, fontWeight: 700 }}>Node Type</div>
                <div style={{ fontSize: 12 }}>
                  {selectedNode.color === '#ef4444' ? 'Critical risk — potential mule ring member' : 'High risk account flagged for monitoring'}
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {loading && (
        <div style={{ position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%,-50%)', color: 'var(--primary)' }}>
          Loading network...
        </div>
      )}

      <ForceGraph2D
        ref={fgRef}
        graphData={data}
        nodeLabel="name"
        nodeRelSize={6}
        nodeColor={n => n.color || '#d4af37'}
        linkColor={l => l.link_type === 'cross_bank' ? '#ef4444' : 'rgba(212,175,55,0.2)'}
        linkWidth={l => l.link_type === 'cross_bank' ? 2 : 1}
        backgroundColor="transparent"
        onNodeClick={node => setSelectedNode(node)}
        nodeCanvasObject={(node, ctx, globalScale) => {
          ctx.fillStyle = node.color || '#d4af37';
          ctx.beginPath();
          ctx.arc(node.x, node.y, 4, 0, 2 * Math.PI, false);
          ctx.fill();
          if (globalScale > 1.5) {
            const fontSize = 10 / globalScale;
            ctx.font = `${fontSize}px Inter`;
            ctx.textAlign = 'center';
            ctx.fillStyle = 'rgba(255,255,255,0.7)';
            ctx.fillText(node.name, node.x, node.y + 8);
          }
        }}
      />

      <div style={{ position: 'absolute', bottom: 20, right: 20, display: 'flex', gap: 10 }}>
        <button className="btn btn-primary btn-sm" onClick={() => fgRef.current?.zoomToFit(400)}>
          <Share2 size={14} /> Center Graph
        </button>
      </div>
    </div>
  );
}
