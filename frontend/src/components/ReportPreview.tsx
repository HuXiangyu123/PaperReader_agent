import { useState, useEffect } from 'react';
import type { Task } from '../types/task';

interface Props {
  taskId: string | null;
  isDone: boolean;
}

export function ReportPreview({ taskId, isDone }: Props) {
  const [markdown, setMarkdown] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!taskId || !isDone) {
      setMarkdown(null);
      return;
    }
    setLoading(true);
    fetch(`/tasks/${taskId}`)
      .then(r => r.json())
      .then((data: Task) => {
        setMarkdown(data.result_markdown || data.error || 'No result');
      })
      .catch(() => setMarkdown('Failed to load result'))
      .finally(() => setLoading(false));
  }, [taskId, isDone]);

  if (!taskId) {
    return (
      <div className="bg-gray-900 rounded-lg border border-gray-800 p-6 text-center text-gray-600">
        Submit an arXiv paper to generate a report
      </div>
    );
  }

  if (!isDone) {
    return (
      <div className="bg-gray-900 rounded-lg border border-gray-800 p-6 text-center text-gray-500">
        Report will appear here when generation completes...
      </div>
    );
  }

  return (
    <div className="bg-gray-900 rounded-lg border border-gray-800 p-6 overflow-y-auto max-h-[600px]">
      {loading ? (
        <p className="text-gray-500">Loading...</p>
      ) : (
        <pre className="whitespace-pre-wrap text-sm text-gray-200 leading-relaxed">{markdown}</pre>
      )}
    </div>
  );
}
