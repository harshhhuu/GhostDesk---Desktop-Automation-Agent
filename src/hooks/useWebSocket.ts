import { useEffect, useRef, useCallback } from 'react';
import { useAppStore } from '../stores/appStore';
import { ChatMessage, Task, PlanStep } from '../stores/types';

const WS_URL = 'ws://127.0.0.1:8765/ws';

export function useWebSocket() {
  const ws = useRef<WebSocket | null>(null);
  const reconnectTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  
  const { 
    addMessage, 
    setAgentStatus, 
    addTask,
    updateTask,
    setActiveTask,
    setProgress,
    setWsSendMessage,
    setTaskRunning,
    setLatestScreenshot,
    setThinking
  } = useAppStore();

  const sendMessage = useCallback((type: string, payload: any): boolean => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify({ type, payload }));
      return true;
    } else {
      console.warn('WebSocket is not connected. Message not sent.');
      return false;
    }
  }, []);

  useEffect(() => {
    setWsSendMessage(sendMessage);
  }, [sendMessage, setWsSendMessage]);

  const connect = useCallback(() => {
    if (ws.current?.readyState === WebSocket.OPEN) return;

    ws.current = new WebSocket(WS_URL);

    ws.current.onopen = () => {
      console.log('WebSocket connected');
      setAgentStatus('idle');
      if (reconnectTimeout.current) clearTimeout(reconnectTimeout.current);
    };

    ws.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log('WS Message received:', data);
        
        const { type, payload } = data;

        switch (type) {
          case 'task:start':
            setAgentStatus('working');
            setTaskRunning(true);
            setThinking(true, 'analyzing', 'Reviewing command & conversational memory...');
            const newTask: Task = {
              id: payload.taskId,
              command: payload.command,
              plan: { task: payload.command, steps: [] },
              status: 'planning',
              stepsTotal: 0,
              stepsCompleted: 0,
              startedAt: new Date()
            };
            addTask(newTask);
            setActiveTask(newTask.id);
            break;

          case 'task:thinking':
            setThinking(true, payload.stage || 'thinking', payload.text || 'Processing...');
            break;

          case 'task:plan':
            setThinking(false);
            updateTask(payload.taskId, {
              status: 'running',
              plan: {
                task: payload.command || '',
                reasoning: payload.reasoning,
                steps: payload.steps.map((s: any) => ({
                  step: s.step,
                  tool: s.tool || '',
                  args: s.args || {},
                  description: s.description,
                  status: 'pending'
                }))
              }
            });
            break;

          case 'task:step:start':
            {
              const state = useAppStore.getState();
              const task = state.tasks.find(t => t.id === payload.taskId);
              if (task && task.plan) {
                const newSteps = [...task.plan.steps];
                const stepIdx = payload.stepIndex - 1;
                if (newSteps[stepIdx]) {
                  newSteps[stepIdx] = { ...newSteps[stepIdx], status: 'running' };
                  updateTask(payload.taskId, { plan: { ...task.plan, steps: newSteps } });
                  setProgress(payload.stepIndex, newSteps.length, newSteps[stepIdx].description);
                }
              }
            }
            break;

          case 'task:step:done':
            {
              const state = useAppStore.getState();
              const task = state.tasks.find(t => t.id === payload.taskId);
              if (task && task.plan) {
                const newSteps = [...task.plan.steps];
                const stepIdx = payload.stepIndex - 1;
                if (newSteps[stepIdx]) {
                  newSteps[stepIdx] = { 
                    ...newSteps[stepIdx], 
                    status: payload.status === 'completed' ? 'completed' : 'failed'
                  };
                  updateTask(payload.taskId, { plan: { ...task.plan, steps: newSteps } });
                }
              }
              // Update LiveView screenshot
              if (payload.screenshot) {
                setLatestScreenshot(payload.screenshot);
              }
            }
            break;

          case 'task:complete':
            const isFailure = payload.status === 'failed' || payload.status === 'cancelled' || !!payload.error;
            setAgentStatus(isFailure ? 'error' : 'idle');
            setTaskRunning(false);
            setThinking(false);
            const assistantMsg: ChatMessage = {
              id: data.id,
              role: 'assistant',
              content: payload.summary,
              reasoning: payload.reasoning,
              timestamp: new Date()
            };
            addMessage(assistantMsg);
            
            updateTask(payload.taskId, { 
              status: (payload.status as any) || (payload.error ? 'failed' : 'completed'),
              error: payload.error,
              result: payload.summary
            });
            setProgress(0, 0, '');
            break;
            
          case 'status':
            if (payload.state) setAgentStatus(payload.state as any);
            break;
        }
      } catch (err) {
        console.error('Failed to parse WebSocket message:', err);
      }
    };

    ws.current.onclose = () => {
      console.log('WebSocket disconnected. Reconnecting in 3s...');
      setAgentStatus('offline');
      reconnectTimeout.current = setTimeout(connect, 3000);
    };

    ws.current.onerror = (err) => {
      console.error('WebSocket error:', err);
      ws.current?.close();
    };
  }, [addMessage, setAgentStatus, addTask, updateTask, setActiveTask, setProgress, setTaskRunning, setLatestScreenshot, setThinking]);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectTimeout.current) clearTimeout(reconnectTimeout.current);
      if (ws.current) {
        ws.current.close();
        ws.current = null;
      }
    };
  }, [connect]);

  return null;
}
