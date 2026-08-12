import { useRef, useEffect } from 'react'
import { useAppStore } from '../../stores/appStore'
import MessageBubble from './MessageBubble'
import InputBar from './InputBar'
import './Chat.css'

export default function ChatView() {
  const messages = useAppStore((s) => s.messages)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  return (
    <div className="chat-view">
      <div className="chat-messages">
        <div className="chat-messages-inner">
          {messages.map((msg, index) => (
            <MessageBubble key={msg.id} message={msg} index={index} />
          ))}
          <div ref={messagesEndRef} />
        </div>
      </div>
      <InputBar />
    </div>
  )
}
