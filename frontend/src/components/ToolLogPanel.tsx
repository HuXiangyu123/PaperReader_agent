import { useRef, useEffect } from 'react';
import type { TaskEvent } from '../types/task';

interface Props {
  events: TaskEvent[];
}

export function ToolLogPanel({ events }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [events.length]);

  return (
    <div className="h-full overflow-y-auto bg-gray-900 rounded-lg border border-gray-800 p-3 font-mono text-xs">
      {events.length === 0 && (
        <p className="text-gray-600">Waiting for events...</p>
      )}
      {events.map((ev, i) => (
        <div key={i} className="py-0.5">
          {ev.type === 'node_start' && (
            <span className="text-blue-400">▶ {ev.node} started</span>
          )}
          {ev.type === 'node_end' && (
            <span className="text-green-400">✓ {ev.node} done{ev.tokens_delta ? ` (${ev.tokens_delta} tokens)` : ''}</span>
          )}
          {ev.type === 'status_change' && (
            <span className="text-yellow-400">⚡ status → {ev.status}</span>
          )}
          {ev.type === 'done' && (
            <span className={ev.status === 'completed' ? 'text-green-300' : 'text-red-400'}>
              ■ Task {ev.status}
            </span>
          )}
        </div>
      ))}
      <div ref={bottomRef} />
    </div>
  );
}
