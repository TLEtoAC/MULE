import { useState, useEffect, useRef } from 'react';
import ForceGraph2D from 'react-force-graph-2d';
import { motion, AnimatePresence } from 'framer-motion';
import { Layers, Share2, X } from 'lucide-react';
import api from '../api';

const CLUSTER_COLORS = ['#d4af37','#ef4444','#3b82f6','#10b981','#f59e0b','#8b5cf6','#ec4899','#06b6d4'];

export default function ClusterView() {
  const fgRef = useRef();
  const [clusters, setClusters] = useState([]);
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [selectedCluster, setSelectedCluster] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.get('/network/clusters')
      .then(r => {
        const clusterList = r.data.clusters || [];
        setClusters(clusterList);

        // Build graph data from clusters
        const nodes = [];
        const links = [];
        clusterList.forEach((cluster, ci) => {
          const color = CLUSTER_COLORS[ci % CLUSTER_COLORS.length];
          cluster.nodes.forEach((n, ni) => {
            nodes.push({
              id: `${cluster.cluster_id}:${n.account_id}`,
              name: n.name,
              account_id: n.account_id,
              risk_score: n.risk_score,
              cluster_id: cluster.cluster_id,
              bank_id: cluster.bank_id,
              color,
              val: n.risk_score * 4
            });
            // Link to first node in cluster (star topology)
            if (ni > 0) {
              links.push({
                source: `${cluster.cluster_id}:${cluster.nodes[0].account_id}`,
                target: `${cluster.cluster_id}:${n.account_id}`,
                cluster_id: cluster.cluster_id,
                color
              });
            }
          });
        });
        setGraphData({ nodes, links });
      })
      .catch(e => setError(e.message || 'Failed to load clusters'))
      .finally(() => setLoading(false));
  }, []);

  const handleNodeClick = (node) => {
    const cluster = clusters.find(c => c.cluster_id === node.cluster_id);
    setSelectedCluster(cluster || null);
  };

  const totalNodes = clusters.reduce((s, c) => s + c.node_count, 0);

  return (
    <div style={{ position: 'relative', height: 'calc(100vh - 160px)' }}>
      {/* Header */}
      <div style={{ position: 'absolute', top: 0, left: 0, right: 0, zIndex: 10, padding: '0 0 16px 0', pointerEvents: 'none' }}>
        <h1 style={{ fontSize: 28, fontWeight: 900 }}>Mule Network Clusters</h1>
        <p style={{ color: 'var(--text-secondary)' }}>Connected-component analysis of high-risk account rings.</p>
      </div>

      {/* Legend */}
      <div style={{ position: 'absolute', top: 80, left: 0, zIndex: 10 }}>
        <div className="glass-card" style={{ padding: '12px 16px', display: 'flex', gap: 16, alignItems: 'center' }}>
          <Layers size={16} color="var(--primary)" />
          <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            {clusters.length} clusters · {totalNodes} nodes
          </span>
          {clusters.slice(0, 5).map((c, i) => (
            <div key={c.cluster_id} style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11 }}>
              <div style={{ width: 8, height: 8, borderRadius: '50%', background: CLUSTER_COLORS[i % CLUSTER_COLORS.length] }} />
              <span style={{ color: 'var(--text-muted)' }}>{c.bank_id?.toUpperCase()} #{c.cluster_id}</span>
            </div>
          ))}
        </div>
      </div>

      {loading && (
        <div style={{ position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%,-50%)', color: 'var(--primary)', zIndex: 20 }}>
          Analyzing mule rings...
        </div>
      )}

      {error && (
        <div style={{ position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%,-50%)', color: 'var(--danger)', zIndex: 20 }}>
          {error}
        </div>
      )}

      {!loading && clusters.length === 0 && !error && (
        <div style={{ position: 'absolute', top: '50%', left: '50%', transform: 'translate(-50%,-50%)', color: 'var(--text-muted)', zIndex: 20, textAlign: 'center' }}>
          No mule clusters detected across connected banks.
        </div>
      )}

      {/* Side panel */}
      <AnimatePresence>
        {selectedCluster && (
          <motion.div
            initial={{ x: 340 }} animate={{ x: 0 }} exit={{ x: 340 }}
            style={{
              position: 'absolute', right: 0, top: 0, bottom: 0, width: 340,
              background: 'rgba(6,14,27,0.97)', borderLeft: '1px solid var(--border)',
              zIndex: 100, padding: 24, overflowY: 'auto'
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
              <div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>CLUSTER</div>
                <div style={{ fontSize: 20, fontWeight: 800, color: CLUSTER_COLORS[(selectedCluster.cluster_id - 1) % CLUSTER_COLORS.length] }}>
                  #{selectedCluster.cluster_id}
                </div>
              </div>
              <button onClick={() => setSelectedCluster(null)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-muted)' }}>
                <X size={20} />
              </button>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 20 }}>
              {[
                { label: 'Bank', value: selectedCluster.bank_id?.toUpperCase() },
                { label: 'Members', value: selectedCluster.node_count },
                { label: 'Total Volume', value: `₹${(selectedCluster.total_volume || 0).toLocaleString()}` },
                { label: 'Avg Risk', value: selectedCluster.nodes?.length ? (selectedCluster.nodes.reduce((s, n) => s + n.risk_score, 0) / selectedCluster.nodes.length).toFixed(2) : 'N/A' },
              ].map(m => (
                <div key={m.label} className="glass-card" style={{ padding: 12 }}>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 4 }}>{m.label}</div>
                  <div style={{ fontWeight: 700, fontSize: 14 }}>{m.value}</div>
                </div>
              ))}
            </div>

            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 10 }}>MEMBER ACCOUNTS</div>
            <div style={{ display: 'grid', gap: 8 }}>
              {selectedCluster.nodes?.map(n => (
                <div key={n.account_id} style={{ padding: '10px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.05)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 2 }}>
                    <span style={{ fontSize: 13, fontWeight: 600 }}>{n.name}</span>
                    <span style={{ fontSize: 12, color: 'var(--danger)', fontWeight: 700 }}>{n.risk_score?.toFixed(2)}</span>
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--text-muted)', fontFamily: 'monospace' }}>{n.account_id}</div>
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="glass-card" style={{ position: 'absolute', top: 140, left: 0, right: selectedCluster ? 340 : 0, bottom: 0, overflow: 'hidden' }}>
        <ForceGraph2D
          ref={fgRef}
          graphData={graphData}
          nodeLabel={n => `${n.name} (${n.bank_id})`}
          nodeColor={n => n.color}
          nodeRelSize={5}
          linkColor={l => l.color || 'rgba(255,255,255,0.1)'}
          backgroundColor="transparent"
          onNodeClick={handleNodeClick}
          nodeCanvasObject={(node, ctx, globalScale) => {
            ctx.fillStyle = node.color;
            ctx.beginPath();
            ctx.arc(node.x, node.y, (node.val || 3), 0, 2 * Math.PI);
            ctx.fill();
            if (globalScale > 1.2) {
              const fontSize = 9 / globalScale;
              ctx.font = `${fontSize}px Inter`;
              ctx.textAlign = 'center';
              ctx.fillStyle = 'rgba(255,255,255,0.6)';
              ctx.fillText(node.name?.split(' ')[0], node.x, node.y + (node.val || 3) + 4);
            }
          }}
        />
      </div>

      <div style={{ position: 'absolute', bottom: 20, right: selectedCluster ? 360 : 20, zIndex: 10 }}>
        <button className="btn btn-primary btn-sm" onClick={() => fgRef.current?.zoomToFit(400)}>
          <Share2 size={14} /> Fit View
        </button>
      </div>
    </div>
  );
}
