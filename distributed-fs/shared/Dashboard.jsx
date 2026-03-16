import React, { useState, useEffect, useCallback } from 'react';

const MASTER = 'http://localhost:6000';

function StatusBadge({ alive }) {
  return (
    <span style={{
      background: alive ? '#dcfce7' : '#fee2e2',
      color: alive ? '#166534' : '#991b1b',
      fontSize: 12,
      fontWeight: 600,
      padding: '2px 10px',
      borderRadius: 20,
      border: `1px solid ${alive ? '#bbf7d0' : '#fecaca'}`
    }}>
      {alive ? '● ONLINE' : '○ OFFLINE'}
    </span>
  );
}

function NodeCard({ node }) {
  return (
    <div style={{
      background: node.alive ? '#fff' : '#fafafa',
      border: `2px solid ${node.alive ? '#bbf7d0' : '#fecaca'}`,
      borderRadius: 12,
      padding: '18px 20px',
      display: 'flex',
      flexDirection: 'column',
      gap: 8,
      opacity: node.alive ? 1 : 0.7,
      transition: 'all 0.3s'
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <span style={{ fontSize: 15, fontWeight: 700, color: '#1a2e22' }}>
          🖥 {node.nodeId}
        </span>
        <StatusBadge alive={node.alive} />
      </div>
      <div style={{ fontSize: 13, color: '#6b7280' }}>
        {node.host}:{node.port}
      </div>
      <div style={{ fontSize: 12, color: '#9ca3af' }}>
        last heartbeat: {new Date(node.lastHeartbeat * 1000).toLocaleTimeString()}
      </div>
    </div>
  );
}

function StatCard({ label, value, icon, color = '#1a5c2e' }) {
  return (
    <div style={{
      background: '#fff',
      border: '1px solid #e5e7eb',
      borderRadius: 12,
      padding: '20px 24px',
      textAlign: 'center'
    }}>
      <div style={{ fontSize: 28, marginBottom: 8 }}>{icon}</div>
      <div style={{ fontSize: 32, fontWeight: 800, color }}>{value}</div>
      <div style={{ fontSize: 13, color: '#6b7280', marginTop: 4 }}>{label}</div>
    </div>
  );
}

export default function Dashboard() {
  const [status, setStatus] = useState(null);
  const [nodes, setNodes] = useState([]);
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [lastRefresh, setLastRefresh] = useState(null);

  const fetchAll = useCallback(async () => {
    try {
      const [statusResp, nodesResp, filesResp] = await Promise.all([
        fetch(`${MASTER}/api/status`),
        fetch(`${MASTER}/api/nodes`),
        fetch(`${MASTER}/api/files`)
      ]);
      setStatus(await statusResp.json());
      const nodesData = await nodesResp.json();
      setNodes(nodesData.nodes || []);
      const filesData = await filesResp.json();
      setFiles(filesData.files || []);
      setLastRefresh(new Date());
    } catch (err) {
      console.error('failed to fetch cluster data:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
    const interval = setInterval(fetchAll, 3000); // refresh every 3s
    return () => clearInterval(interval);
  }, [fetchAll]);

  if (loading) {
    return (
      <div style={{ minHeight: '100vh', background: '#f9fafb', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <div style={{ fontSize: 16, color: '#6b7280' }}>Connecting to master node...</div>
      </div>
    );
  }

  if (!status) {
    return (
      <div style={{ minHeight: '100vh', background: '#f9fafb', display: 'flex', alignItems: 'center', justifyContent: 'center', flexDirection: 'column', gap: 12 }}>
        <div style={{ fontSize: 32 }}>🔴</div>
        <div style={{ fontSize: 16, color: '#991b1b', fontWeight: 600 }}>Master node unreachable</div>
        <div style={{ fontSize: 13, color: '#6b7280' }}>Make sure master.py is running on port 6000</div>
        <button onClick={fetchAll} style={{ marginTop: 8, padding: '8px 20px', background: '#1a5c2e', color: '#fff', border: 'none', borderRadius: 8, cursor: 'pointer', fontSize: 14 }}>
          Retry
        </button>
      </div>
    );
  }

  const healthPct = status.totalChunks > 0
    ? Math.round((status.healthyChunks / status.totalChunks) * 100)
    : 100;

  return (
    <div style={{ minHeight: '100vh', background: '#f9fafb', fontFamily: "'DM Sans', -apple-system, sans-serif" }}>

      {/* navbar */}
      <nav style={{
        background: '#fff',
        borderBottom: '1px solid #e5e7eb',
        padding: '0 40px',
        height: 60,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        position: 'sticky',
        top: 0,
        zIndex: 100,
        boxShadow: '0 1px 4px rgba(0,0,0,0.06)'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{ fontSize: 22 }}>🗄</span>
          <div>
            <div style={{ fontSize: 17, fontWeight: 700, color: '#1a2e22', letterSpacing: -0.3 }}>DistFS</div>
            <div style={{ fontSize: 11, color: '#9ca3af' }}>Distributed File System</div>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          {lastRefresh && (
            <span style={{ fontSize: 12, color: '#9ca3af' }}>
              updated {lastRefresh.toLocaleTimeString()}
            </span>
          )}
          <button onClick={fetchAll} style={{
            background: '#f3f4f6',
            border: '1px solid #e5e7eb',
            borderRadius: 8,
            padding: '6px 14px',
            fontSize: 13,
            cursor: 'pointer',
            color: '#374151'
          }}>
            ↻ Refresh
          </button>
        </div>
      </nav>

      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '36px 40px' }}>

        {/* stat cards */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 16, marginBottom: 32 }}>
          <StatCard icon="🖥" label="Total Nodes" value={status.totalNodes} />
          <StatCard
            icon="✅"
            label="Alive Nodes"
            value={status.aliveNodes}
            color={status.aliveNodes === status.totalNodes ? '#166534' : '#b45309'}
          />
          <StatCard icon="📁" label="Files Stored" value={status.totalFiles} />
          <StatCard icon="🧩" label="Total Chunks" value={status.totalChunks} />
          <StatCard
            icon="❤️"
            label="Cluster Health"
            value={`${healthPct}%`}
            color={healthPct === 100 ? '#166534' : healthPct > 60 ? '#b45309' : '#991b1b'}
          />
        </div>

        {/* replication info bar */}
        <div style={{
          background: '#f0fdf4',
          border: '1px solid #bbf7d0',
          borderRadius: 10,
          padding: '12px 20px',
          marginBottom: 28,
          display: 'flex',
          alignItems: 'center',
          gap: 12,
          fontSize: 13,
          color: '#166534'
        }}>
          <span style={{ fontSize: 16 }}>ℹ️</span>
          <span>
            Replication factor: <strong>{status.replicationFactor}x</strong> —
            every chunk is stored on {status.replicationFactor} nodes.
            Chunk size: <strong>{status.chunkSize} bytes</strong>.
            System can survive <strong>{status.replicationFactor - 1} node failures</strong> without data loss.
          </span>
        </div>

        {/* nodes section */}
        <div style={{ marginBottom: 32 }}>
          <h2 style={{ fontSize: 16, fontWeight: 700, color: '#1a2e22', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
            🖥 Storage Nodes
            <span style={{ fontSize: 13, fontWeight: 400, color: '#6b7280' }}>
              (auto-refreshes every 3s)
            </span>
          </h2>
          {nodes.length === 0 ? (
            <div style={{ background: '#fff', border: '2px dashed #e5e7eb', borderRadius: 12, padding: '32px', textAlign: 'center', color: '#9ca3af' }}>
              No nodes registered yet. Start node.py instances to see them here.
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 14 }}>
              {nodes.map(node => <NodeCard key={node.nodeId} node={node} />)}
            </div>
          )}
        </div>

        {/* files section */}
        <div>
          <h2 style={{ fontSize: 16, fontWeight: 700, color: '#1a2e22', marginBottom: 16 }}>
            📁 Stored Files
          </h2>
          {files.length === 0 ? (
            <div style={{ background: '#fff', border: '2px dashed #e5e7eb', borderRadius: 12, padding: '32px', textAlign: 'center', color: '#9ca3af' }}>
              No files uploaded yet. Use client.py to upload files.
            </div>
          ) : (
            <div style={{ background: '#fff', border: '1px solid #e5e7eb', borderRadius: 12, overflow: 'hidden' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ background: '#f9fafb', borderBottom: '1px solid #e5e7eb' }}>
                    {['File ID', 'Name', 'Size', 'Chunks', 'Uploaded'].map(h => (
                      <th key={h} style={{ textAlign: 'left', padding: '12px 16px', fontSize: 12, fontWeight: 600, color: '#6b7280', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {files.map((file, i) => (
                    <tr key={file.fileId} style={{ borderBottom: i < files.length - 1 ? '1px solid #f3f4f6' : 'none' }}>
                      <td style={{ padding: '12px 16px', fontSize: 13, fontFamily: 'monospace', color: '#6b7280' }}>
                        {file.fileId}
                      </td>
                      <td style={{ padding: '12px 16px', fontSize: 14, fontWeight: 500, color: '#1a2e22' }}>
                        {file.name}
                      </td>
                      <td style={{ padding: '12px 16px', fontSize: 13, color: '#6b7280' }}>
                        {file.size} bytes
                      </td>
                      <td style={{ padding: '12px 16px', fontSize: 13, color: '#6b7280' }}>
                        {file.chunks?.length || 0}
                      </td>
                      <td style={{ padding: '12px 16px', fontSize: 13, color: '#9ca3af' }}>
                        {new Date(file.uploadedAt * 1000).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
