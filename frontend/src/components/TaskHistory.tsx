import { useState, useEffect } from 'react';

interface TaskSummary {
  task_id: string;
  status: string;
  created_at: string;
}

interface Props {
  onSelect: (taskId: string) => void;
  refreshTrigger: number;
}

export function TaskHistory({ onSelect, refreshTrigger }: Props) {
  const [tasks, setTasks] = useState<TaskSummary[]>([]);

  useEffect(() => {
    fetch('/tasks')
      .then(r => r.json())
      .then(setTasks)
      .catch(() => {});
  }, [refreshTrigger]);

  if (tasks.length === 0) return null;

  return (
    <div className="space-y-1">
      <h3 className="text-xs font-medium text-gray-500 uppercase tracking-wider">History</h3>
      {tasks.map(t => (
        <button
          key={t.task_id}
          onClick={() => onSelect(t.task_id)}
          className="w-full text-left px-3 py-2 rounded-lg hover:bg-gray-800 transition-colors text-sm"
        >
          <span className="text-gray-300">{t.task_id.slice(0, 8)}...</span>
          <span className={`ml-2 text-xs ${
            t.status === 'completed' ? 'text-green-400' :
            t.status === 'failed' ? 'text-red-400' :
            t.status === 'running' ? 'text-blue-400' : 'text-gray-500'
          }`}>
            {t.status}
          </span>
        </button>
      ))}
    </div>
  );
}
