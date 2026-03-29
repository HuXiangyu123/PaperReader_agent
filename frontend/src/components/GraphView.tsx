import { useMemo } from 'react';
import { ReactFlow, Background, Controls, type Node, type Edge } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import type { NodeName, NodeStatus } from '../types/task';
import { GRAPH_NODES } from '../types/task';

interface Props {
  nodeStatuses: Record<NodeName, NodeStatus>;
}

const STATUS_COLORS: Record<NodeStatus, string> = {
  pending: '#374151',
  running: '#2563eb',
  done: '#16a34a',
  failed: '#dc2626',
  skipped: '#6b7280',
};

const NODE_LABELS: Record<NodeName, string> = {
  input_parse: 'Input Parse',
  ingest_source: 'Ingest Source',
  extract_document_text: 'Extract Text',
  normalize_metadata: 'Normalize',
  retrieve_evidence: 'Retrieve Evidence',
  draft_report: 'Draft Report',
  repair_report: 'Repair Report',
  resolve_citations: 'Resolve Citations',
  verify_claims: 'Verify Claims',
  apply_policy: 'Apply Policy',
  format_output: 'Format Output',
};

export function GraphView({ nodeStatuses }: Props) {
  const { nodes, edges } = useMemo(() => {
    const nodes: Node[] = GRAPH_NODES.map((name, i) => ({
      id: name,
      position: { x: 60, y: i * 70 },
      data: { label: NODE_LABELS[name] },
      style: {
        background: STATUS_COLORS[nodeStatuses[name]],
        color: '#fff',
        border: nodeStatuses[name] === 'running' ? '2px solid #60a5fa' : '1px solid #4b5563',
        borderRadius: '8px',
        padding: '8px 16px',
        fontSize: '13px',
        fontWeight: nodeStatuses[name] === 'running' ? 600 : 400,
        minWidth: '160px',
        textAlign: 'center' as const,
        boxShadow: nodeStatuses[name] === 'running' ? '0 0 12px rgba(37,99,235,0.4)' : 'none',
      },
    }));

    const edges: Edge[] = [];
    for (let i = 0; i < GRAPH_NODES.length - 1; i++) {
      edges.push({
        id: `${GRAPH_NODES[i]}-${GRAPH_NODES[i + 1]}`,
        source: GRAPH_NODES[i],
        target: GRAPH_NODES[i + 1],
        animated: nodeStatuses[GRAPH_NODES[i]] === 'running',
        style: { stroke: '#4b5563' },
      });
    }

    return { nodes, edges };
  }, [nodeStatuses]);

  return (
    <div className="h-full w-full">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        proOptions={{ hideAttribution: true }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        panOnDrag={false}
        zoomOnScroll={false}
      >
        <Background color="#1f2937" gap={16} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
