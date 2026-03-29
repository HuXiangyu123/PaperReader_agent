import { useState, useEffect, useRef } from 'react';
import type { TaskEvent, NodeName, NodeStatus } from '../types/task';
import { GRAPH_NODES } from '../types/task';

interface SSEState {
  nodeStatuses: Record<NodeName, NodeStatus>;
  events: TaskEvent[];
  isDone: boolean;
  error: string | null;
}

export function useTaskSSE(taskId: string | null) {
  const [state, setState] = useState<SSEState>({
    nodeStatuses: Object.fromEntries(GRAPH_NODES.map(n => [n, 'pending'])) as Record<NodeName, NodeStatus>,
    events: [],
    isDone: false,
    error: null,
  });
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!taskId) return;

    setState({
      nodeStatuses: Object.fromEntries(GRAPH_NODES.map(n => [n, 'pending'])) as Record<NodeName, NodeStatus>,
      events: [],
      isDone: false,
      error: null,
    });

    const es = new EventSource(`/tasks/${taskId}/events`);
    esRef.current = es;

    es.onmessage = (e) => {
      try {
        const event: TaskEvent = JSON.parse(e.data);
        setState(prev => {
          const newStatuses = { ...prev.nodeStatuses };
          if (event.type === 'node_start' && event.node) {
            newStatuses[event.node as NodeName] = 'running';
          } else if (event.type === 'node_end' && event.node) {
            newStatuses[event.node as NodeName] = 'done';
          }
          const isDone = event.type === 'done';
          return {
            nodeStatuses: newStatuses,
            events: [...prev.events, event],
            isDone,
            error: event.type === 'done' && event.status === 'failed' ? 'Task failed' : prev.error,
          };
        });
        if (event.type === 'done') {
          es.close();
        }
      } catch {
        // ignore parse errors
      }
    };

    es.onerror = () => {
      setState(prev => ({ ...prev, error: 'SSE connection lost', isDone: true }));
      es.close();
    };

    return () => {
      es.close();
      esRef.current = null;
    };
  }, [taskId]);

  return state;
}
