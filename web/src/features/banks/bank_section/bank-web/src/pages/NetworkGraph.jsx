import { useState, useEffect, useRef, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import ForceGraph2D from 'react-force-graph-2d';
import { Search, ZoomIn, ZoomOut, Maximize2, Info, Activity } from 'lucide-react';
import api from '../api';

const LEGEND = [
  { label: 'Confirmed Mule', color: '#ef4444', size: 10 },
  { label: 'High Risk', color: '#f59e0b', size: 7 },
  { label: 'Medium Risk', color: '#6366f1', size: 6 },
  { label: 'Low Risk', color: '#10b981', size: 5 },
  { label: 'Unknown', color: '#6b7280', size: 5 },
];

export default function NetworkGraph() {
  const { accountId: paramId } = useParams();
  const navigate = useNavigate();
  const [searchInput, setSearchInput] = useState(paramId || '');
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [loading, setLoading] = useState(false);
  const [depth, setDepth] = useState(2);
  const [selectedNode, setSelectedNode] = useState(null);
  const [stats, setStats] = useState(null);
  const [dimensions, setDimensions] = useState({ width: 800, height: 560 });
  const graphRef = useRef();
  const containerRef = useRef();

  const loadGraph = useCallback((id) => {
    if (!id) return;
    setLoading(true);
    setSelectedNode(null);
    api.get(`/network/${id}`, { params: { depth } })
      .then(r => {
        const nodes = (r.data.nodes || []).map(n => ({
          id: n.id, name: n.name, risk_score: n.risk_score, is_mule: n.is_mule,
          risk_tier: n.risk_tier, depth: n.depth
        }));
        const links = (r.data.edges || []).map(e => ({
          source: e.source, target: e.target, amount: e.amount, tx_count: e.tx_count
        }));
        setGraphData({ nodes, links });
        setStats({
          total: nodes.length,
          mules: nodes.filter(n => n.is_mule).length,
          high: nodes.filter(n => n.risk_tier === 'High').length,
          edges: links.length,
        });
      })
      .finally(() => setLoading(false));
  }, [depth]);

  useEffect(() => { if (paramId) loadGraph(paramId); }, [paramId]);

  // Track container size for proper graph dimensions
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver(entries => {
      const { width, height } = entries[0].contentRect;
      if (width > 0) setDimensions({ width, height: 560 });
    });
    ro.observe(el);
    // Set initial size
    setDimensions({ width: el.offsetWidth || 800, height: 560 });
    return () => ro.disconnect();
  }, []);

  const nodeColor = (node) => {
    if (node.is_mule) return '#ef4444';
    if (node.risk_tier === 'Critical') return '#dc2626';
    if (node.risk_tier === 'High') return '#f59e0b';
    if (node.risk_tier === 'Medium') return '#6366f1';
    if (node.risk_tier === 'Low') return '#10b981';
    return '#6b7280';
  };

  const nodeSize = (node) => {
    if (node.is_mule) return 10;
    if (node.risk_tier === 'Critical' || node.risk_tier === 'High') return 7;
    if (node.risk_tier === 'Medium') return 6;
    return 5;
  };

  const paintNode = useCallback((node, ctx, globalScale) => {
    const r = nodeSize(node);
    const color = nodeColor(node);
    const isSelected = selectedNode?.id === node.id;

    // Outer glow for mules or selected
    if (node.is_mule || isSelected) {
      const glowR = r + (isSelected ? 8 : 5);
      const gradient = ctx.createRadialGradient(node.x, node.y, r, node.x, node.y, glowR);
      gradient.addColorStop(0, color + '55');
      gradient.addColorStop(1, color + '00');
      ctx.beginPath();
      ctx.arc(node.x, node.y, glowR, 0, 2 * Math.PI);
      ctx.fillStyle = gradient;
      ctx.fill();
    }

    // Node circle
    ctx.beginPath();
    ctx.arc(node.x, node.y, r, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    ctx.fill();

    // Border
    ctx.strokeStyle = isSelected ? 'white' : 'rgba(255,255,255,0.2)';
    ctx.lineWidth = isSelected ? 2 : 0.5;
    ctx.stroke();

    // Label (only when zoomed in enough)
    if (globalScale > 1.5 || node.depth === 0) {
      const fontSize = Math.max(8, 11 / globalScale);
      ctx.font = `${node.depth === 0 ? 'bold ' : ''}${fontSize}px Inter, sans-serif`;
      ctx.fillStyle = node.depth === 0 ? 'white' : 'rgba(255,255,255,0.7)';
      ctx.textAlign = 'center';
      ctx.fillText(node.id.slice(0, 10), node.x, node.y + r + fontSize + 1);
    }
  }, [selectedNode]);

  const handleNodeClick = useCallback((node) => {
    setSelectedNode(node);
  }, []);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Network Graph</h1>
          <div style={{ fontSize: 13, color: 'var(--text-secondary)', marginTop: 4 }}>Transaction relationship visualization</div>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <select className="input" value={depth} onChange={e => setDepth(Number(e.target.value))} style={{ width: 130 }}>
            <option value={1}>Depth 1 (direct)</option>
            <option value={2}>Depth 2 (2-hop)</option>
            <option value={3}>Depth 3 (3-hop)</option>
          </select>
          <div style={{ position: 'relative' }}>
            <Search size={14} style={{ position: 'absolute', left: 11, top: 11, color: 'var(--text-secondary)' }} />
            <input className="input" placeholder="Account ID..." value={searchInput}
              onChange={e => setSearchInput(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') loadGraph(searchInput); }}
              style={{ paddingLeft: 34, width: 220 }} />
          </div>
          <button className="btn btn-primary btn-sm" onClick={() => loadGraph(searchInput)} disabled={loading}>
            {loading ? 'Loading...' : 'Visualize'}
          </button>
        </div>
      </div>

      {/* Stats bar */}
      {stats && (
        <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}
          style={{ display: 'flex', gap: 12, marginBottom: 16 }}>
          {[
            { label: 'Nodes', value: stats.total, color: 'var(--accent)' },
            { label: 'Edges', value: stats.edges, color: 'var(--text-secondary)' },
            { label: 'Mule Accounts', value: stats.mules, color: 'var(--danger)' },
            { label: 'High Risk', value: stats.high, color: 'var(--warning)' },
          ].map(s => (
            <div key={s.label} className="glass-card" style={{ flex: 1, padding: '10px 16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{s.label}</span>
              <span style={{ fontSize: 18, fontWeight: 800, color: s.color }}>{s.value}</span>
            </div>
          ))}
        </motion.div>
      )}

      <div style={{ display: 'flex', gap: 16 }}>
        {/* Graph */}
        <motion.div className="glass-card" ref={containerRef} initial={{ opacity: 0 }} animate={{ opacity: 1 }}
          style={{ flex: 1, height: 560, position: 'relative', overflow: 'hidden', padding: 0 }}>
          {loading && (
            <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', zIndex: 10, background: 'rgba(7,7,16,0.7)', gap: 12 }}>
              <div style={{ width: 36, height: 36, border: '3px solid var(--accent)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin-slow 0.8s linear infinite' }} />
              <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>Building graph...</div>
            </div>
          )}
          {graphData.nodes.length > 0 ? (
            <ForceGraph2D
              ref={graphRef}
              graphData={graphData}
              nodeCanvasObject={paintNode}
              onNodeClick={handleNodeClick}
              linkColor={(link) => {
                const amt = link.amount || 0;
                if (amt > 1000000) return 'rgba(239,68,68,0.4)';
                if (amt > 100000) return 'rgba(245,158,11,0.3)';
                return 'rgba(99,102,241,0.15)';
              }}
              linkWidth={(link) => Math.min(Math.log((link.amount || 1000) / 1000 + 1), 4)}
              linkDirectionalArrowLength={4}
              linkDirectionalArrowRelPos={1}
              linkDirectionalParticles={2}
              linkDirectionalParticleWidth={1.5}
              linkDirectionalParticleColor={() => 'rgba(99,102,241,0.6)'}
              backgroundColor="transparent"
              width={dimensions.width}
              height={dimensions.height}
              cooldownTicks={100}
              nodeRelSize={1}
            />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%', gap: 12, color: 'var(--text-secondary)' }}>
              <Activity size={40} style={{ opacity: 0.3 }} />
              <div style={{ fontSize: 14 }}>Enter an Account ID to visualize its transaction network</div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Nodes represent accounts, edges represent transaction flows</div>
            </div>
          )}

          {/* Zoom controls */}
          <div style={{ position: 'absolute', bottom: 16, right: 16, display: 'flex', flexDirection: 'column', gap: 4 }}>
            {[
              { icon: <ZoomIn size={14} />, action: () => graphRef.current?.zoom(1.5, 400) },
              { icon: <ZoomOut size={14} />, action: () => graphRef.current?.zoom(0.7, 400) },
              { icon: <Maximize2 size={14} />, action: () => graphRef.current?.zoomToFit(400) },
            ].map((b, i) => (
              <button key={i} className="btn btn-ghost btn-sm" onClick={b.action} style={{ padding: '8px', background: 'rgba(10,10,20,0.8)' }}>{b.icon}</button>
            ))}
          </div>
        </motion.div>

        {/* Side panel */}
        <div style={{ width: 220, display: 'flex', flexDirection: 'column', gap: 12 }}>
          {/* Legend */}
          <div className="glass-card" style={{ padding: '16px' }}>
            <div style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.8px', color: 'var(--text-muted)', marginBottom: 12 }}>Legend</div>
            {LEGEND.map(l => (
              <div key={l.label} style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                <div style={{ width: l.size * 2, height: l.size * 2, borderRadius: '50%', background: l.color, flexShrink: 0, boxShadow: `0 0 6px ${l.color}66` }} />
                <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{l.label}</span>
              </div>
            ))}
            <div className="divider" />
            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Edge color = transaction volume</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4, marginTop: 8 }}>
              {[{ color: 'rgba(239,68,68,0.6)', label: '> ₹10L' }, { color: 'rgba(245,158,11,0.5)', label: '> ₹1L' }, { color: 'rgba(99,102,241,0.4)', label: 'Other' }].map(e => (
                <div key={e.label} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <div style={{ width: 24, height: 2, background: e.color, borderRadius: 1 }} />
                  <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>{e.label}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Selected node info */}
          {selectedNode && (
            <motion.div className="glass-card" initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} style={{ padding: '16px' }}>
              <div style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.8px', color: 'var(--text-muted)', marginBottom: 12 }}>
                <Info size={11} style={{ marginRight: 4 }} />Selected Node
              </div>
              <div style={{ fontSize: 12, fontFamily: 'monospace', color: 'var(--accent-light)', fontWeight: 700, marginBottom: 8, wordBreak: 'break-all' }}>{selectedNode.id}</div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 4 }}>{selectedNode.name}</div>
              <div style={{ marginBottom: 6 }}>
                <span className={`badge badge-${selectedNode.risk_tier === 'Critical' ? 'critical' : selectedNode.risk_tier === 'High' ? 'high' : selectedNode.risk_tier === 'Medium' ? 'medium' : 'low'}`}>
                  {selectedNode.risk_tier || 'Unknown'}
                </span>
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>Score: <strong style={{ color: 'var(--text-primary)' }}>{(selectedNode.risk_score || 0).toFixed(1)}</strong></div>
              {selectedNode.is_mule && <div className="badge badge-critical" style={{ marginTop: 8, display: 'block', textAlign: 'center' }}>⚠ MULE</div>}
              <button className="btn btn-ghost btn-sm" style={{ width: '100%', marginTop: 10, fontSize: 11 }}
              onClick={() => navigate(`/app/accounts/${selectedNode.id}`)}>
                View Profile ↗
              </button>
            </motion.div>
          )}

          {/* Tips */}
          <div className="glass-card" style={{ padding: '14px', fontSize: 11, color: 'var(--text-muted)', lineHeight: 1.7 }}>
            <div style={{ fontWeight: 700, marginBottom: 6, color: 'var(--text-secondary)' }}>Tips</div>
            Click a node to inspect it<br />
            Scroll to zoom<br />
            Drag to pan<br />
            Drag nodes to reposition
          </div>
        </div>
      </div>
    </div>
  );
}
