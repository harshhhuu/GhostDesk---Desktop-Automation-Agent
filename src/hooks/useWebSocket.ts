import { useWorkflow } from '../components/Chat/WorkflowReview'
import { useMailCampaign } from '../components/Chat/MailCampaign'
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
    setThinking,
    setLastTaskStatus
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
      const store = useAppStore.getState();
      setAgentStatus(store.isTaskRunning || store.isThinking ? 'working' : 'idle');
      if (reconnectTimeout.current) clearTimeout(reconnectTimeout.current);
    };

    ws.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log('WS Message received:', data);
        
        const { type, payload } = data;

        switch (type) {
          case 'task:rejected':
            addMessage({ id: data.id, role: 'assistant', content: payload.error || 'The task could not be started.', timestamp: new Date() });
            break;
          case 'chat:reply':
            addMessage({ id: data.id, role: 'assistant', content: payload.reply || 'Hello! What would you like me to do?', timestamp: new Date() });
            break;
          case 'error':
            addMessage({ id: data.id, role: 'assistant', content: payload.message || 'The backend encountered an error.', timestamp: new Date() });
            break;
          case 'task:start':
            setAgentStatus('working');
            setTaskRunning(true);
            setLastTaskStatus(null);
            setLatestScreenshot(null);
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
            if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
            setThinking(true, payload.stage || 'thinking', payload.text || 'Processing...');
            break;

          case 'task:plan':
            if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
            setThinking(false);
            setTaskRunning(true);
            setAgentStatus('working');
            if (payload.steps && payload.steps.length > 0) {
              setProgress(1, payload.steps.length, payload.steps[0].description || '');
            }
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
              if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
              setTaskRunning(true);
              setAgentStatus('working');
              setThinking(false);
              const state = useAppStore.getState();
              const task = state.tasks.find(t => t.id === payload.taskId);
              const total = payload.totalSteps || (task?.plan?.steps?.length) || (state.totalSteps > 0 ? state.totalSteps : 1);
              const desc = payload.description || (task?.plan?.steps?.[payload.stepIndex - 1]?.description) || '';
              setProgress(payload.stepIndex, total, desc);

              if (task && task.plan) {
                const newSteps = [...task.plan.steps];
                const stepIdx = payload.stepIndex - 1;
                if (newSteps[stepIdx]) {
                  newSteps[stepIdx] = { ...newSteps[stepIdx], status: 'running' };
                  updateTask(payload.taskId, { plan: { ...task.plan, steps: newSteps } });
                }
              }
            }
            break;

          case 'workflow:review':
            if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
            useWorkflow.getState().setReview(payload);
            break;
          case 'workflow:review:closed':
            if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
            if (useWorkflow.getState().review?.token === payload.token) useWorkflow.getState().setReview(null);
            break;
          case 'workflow:progress':
            if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
            useWorkflow.getState().setProgress(payload.description);
            setProgress(payload.index, payload.total, payload.description);
            if (payload.screenshot) setLatestScreenshot(payload.screenshot);
            break;
          case 'mail:preview':
            if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
            useMailCampaign.getState().setPreview(payload);
            break;
          case 'mail:progress':
            if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
            useMailCampaign.getState().setProgress(payload.description);
            setProgress(payload.index, payload.total, payload.description);
            if (payload.screenshot) setLatestScreenshot(payload.screenshot);
            break;
          case 'task:step:done':
            {
              if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
              // Always update live screenshot for both main app and desktop notch
              if (payload.screenshot) {
                setLatestScreenshot(payload.screenshot);
              }
              const state = useAppStore.getState();
              const task = state.tasks.find(t => t.id === payload.taskId);
              if (task && task.plan) {
                const newSteps = [...task.plan.steps];
                const stepIdx = payload.stepIndex - 1;
                if (newSteps[stepIdx]) {
                  newSteps[stepIdx] = { 
                    ...newSteps[stepIdx], 
                    status: payload.status === 'completed' ? 'completed' : payload.status === 'blocked' ? 'blocked' : 'failed'
                  };
                  updateTask(payload.taskId, { plan: { ...task.plan, steps: newSteps } });
                }
              }
            }
            break;

          case 'task:complete':
            if (payload.taskId && useAppStore.getState().activeTaskId !== payload.taskId) break
            useWorkflow.getState().setReview(null);
            useWorkflow.getState().setProgress('');
            useMailCampaign.getState().setPreview(null);
            const isFailure = payload.status === 'failed' || payload.status === 'cancelled' || !!payload.error;
            setLastTaskStatus(payload.status || (payload.error ? 'failed' : 'completed'));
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
            if (!payload.conversation_id || payload.conversation_id === useAppStore.getState().activeConversationId) addMessage(assistantMsg);
            
            updateTask(payload.taskId, { 
              status: (payload.status as any) || (payload.error ? 'failed' : 'completed'),
              error: payload.error,
              result: payload.summary
            });
            setActiveTask(null)
            // Keep completed badge visible on notch for 4s before resetting
            setTimeout(() => {
              if (!useAppStore.getState().isTaskRunning) setProgress(0, 0, '');
            }, 4000);
            break;

          case 'app:quit:request':
            // The main renderer owns the task transcript and performs the app-wide quit.
            if (window.location.search.includes('view=notch')) break
            if (window.electronAPI?.quitApp) {
              void window.electronAPI.quitApp().catch((error) => {
                console.error('Could not quit GhostDesk:', error)
              })
            } else {
              addMessage({ id: data.id, role: 'assistant', content: 'GhostDesk could not close because application controls are unavailable in this window.', timestamp: new Date() })
            }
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
  }, [addMessage, setAgentStatus, addTask, updateTask, setActiveTask, setProgress, setTaskRunning, setLatestScreenshot, setThinking, setLastTaskStatus]);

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
