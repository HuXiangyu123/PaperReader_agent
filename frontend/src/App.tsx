import { useState } from 'react';
import { TaskSubmitForm } from './components/TaskSubmitForm';
import { GraphView } from './components/GraphView';
import { ToolLogPanel } from './components/ToolLogPanel';
import { ProgressBar } from './components/ProgressBar';
import { ReportPreview } from './components/ReportPreview';
import { TaskHistory } from './components/TaskHistory';
import { useTaskSSE } from './hooks/useTaskSSE';
import './index.css';

function App() {
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const sse = useTaskSSE(activeTaskId);

  const handleTaskCreated = (taskId: string) => {
    setActiveTaskId(taskId);
    setRefreshTrigger(n => n + 1);
  };

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100 flex flex-col">
      <header className="border-b border-gray-800 px-6 py-4">
        <h1 className="text-xl font-semibold tracking-tight">
          Literature Report Agent
        </h1>
        <p className="text-sm text-gray-400 mt-1">
          11-node StateGraph · Citation Verification · Real-time Progress
        </p>
      </header>

      <div className="px-6 py-4 border-b border-gray-800">
        <TaskSubmitForm onTaskCreated={handleTaskCreated} />
      </div>

      {activeTaskId && (
        <div className="px-6 py-3">
          <ProgressBar nodeStatuses={sse.nodeStatuses} />
        </div>
      )}

      <div className="flex-1 flex min-h-0 px-6 py-4 gap-4">
        {/* Left: Graph */}
        <div className="w-72 flex-shrink-0">
          <div className="h-[660px] bg-gray-900 rounded-lg border border-gray-800">
            <GraphView nodeStatuses={sse.nodeStatuses} />
          </div>
          <div className="mt-4">
            <TaskHistory onSelect={setActiveTaskId} refreshTrigger={refreshTrigger} />
          </div>
        </div>

        {/* Center: Report */}
        <div className="flex-1 min-w-0">
          <ReportPreview taskId={activeTaskId} isDone={sse.isDone} />
        </div>

        {/* Right: Logs */}
        <div className="w-80 flex-shrink-0">
          <div className="h-[660px]">
            <ToolLogPanel events={sse.events} />
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;
