import { useState } from 'react';

interface Props {
  onTaskCreated: (taskId: string) => void;
}

export function TaskSubmitForm({ onTaskCreated }: Props) {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim()) return;
    setLoading(true);
    try {
      const resp = await fetch('/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ input_type: 'arxiv', input_value: input.trim() }),
      });
      const data = await resp.json();
      onTaskCreated(data.task_id);
      setInput('');
    } catch (err) {
      console.error('Failed to create task:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true);
    try {
      const text = await file.text();
      const resp = await fetch('/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ input_type: 'pdf', input_value: text }),
      });
      const data = await resp.json();
      onTaskCreated(data.task_id);
    } catch (err) {
      console.error('Failed to upload PDF:', err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex gap-3 items-end">
      <div className="flex-1">
        <label className="block text-sm text-gray-400 mb-1">arXiv ID or URL</label>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="e.g. 1706.03762 or https://arxiv.org/abs/1706.03762"
          className="w-full px-3 py-2 bg-gray-900 border border-gray-700 rounded-lg text-sm text-gray-100 placeholder-gray-600 focus:outline-none focus:border-blue-500 transition-colors"
          disabled={loading}
        />
      </div>
      <button
        type="submit"
        disabled={loading || !input.trim()}
        className="px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:bg-gray-700 disabled:text-gray-500 text-sm font-medium rounded-lg transition-colors"
      >
        {loading ? 'Submitting...' : 'Generate Report'}
      </button>
      <label className="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-sm font-medium rounded-lg cursor-pointer transition-colors">
        Upload PDF
        <input type="file" accept=".pdf,.txt" onChange={handleFileUpload} className="hidden" />
      </label>
    </form>
  );
}
