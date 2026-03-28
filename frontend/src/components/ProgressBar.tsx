import type { NodeName, NodeStatus } from '../types/task';
import { GRAPH_NODES } from '../types/task';

interface Props {
  nodeStatuses: Record<NodeName, NodeStatus>;
}

export function ProgressBar({ nodeStatuses }: Props) {
  const done = GRAPH_NODES.filter(n => nodeStatuses[n] === 'done').length;
  const pct = Math.round((done / GRAPH_NODES.length) * 100);
  const running = GRAPH_NODES.find(n => nodeStatuses[n] === 'running');

  return (
    <div>
      <div className="flex justify-between text-xs text-gray-400 mb-1">
        <span>{running ? `Running: ${running}` : done === GRAPH_NODES.length ? 'Complete' : 'Idle'}</span>
        <span>{done}/{GRAPH_NODES.length} nodes ({pct}%)</span>
      </div>
      <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
        <div
          className="h-full bg-blue-500 transition-all duration-300 rounded-full"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
