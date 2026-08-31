"use client";

import { memo } from 'react';
import { motion } from 'framer-motion';
import { Sparkles, User } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface ChatMessageProps {
  type: 'ai' | 'user';
  content: string;
  timestamp?: string;
}

/**
 * ChatMessage - Display AI and user messages with premium styling
 */
function ChatMessageImpl({ type, content, timestamp }: ChatMessageProps) {
  const isAI = type === 'ai';
  
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.2, 0.9, 0.2, 1] }}
      className="px-6 py-6"
      style={{
        background: isAI ? 'rgba(108, 0, 255, 0.02)' : 'transparent',
      }}
    >
      <div className="max-w-4xl mx-auto flex gap-4">
        {/* Avatar */}
        <motion.div 
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ delay: 0.1, duration: 0.2 }}
          className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
          style={{
            background: isAI 
              ? 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 100%)'
              : '#E5E7EB',
            boxShadow: isAI 
              ? '0 4px 12px rgba(108, 0, 255, 0.25)'
              : 'none',
          }}
        >
          {isAI ? (
            <Sparkles className="w-4 h-4 text-white" />
          ) : (
            <User className="w-4 h-4 text-gray-600" />
          )}
        </motion.div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          {/* Role label */}
          <p 
            className="text-xs font-semibold mb-2 uppercase tracking-wider"
            style={{ color: isAI ? '#6C00FF' : '#6B7280' }}
          >
            {isAI ? 'ALEX' : 'You'}
          </p>

          {/* Message content */}
          <div
            className="text-base leading-relaxed max-w-none chat-markdown"
            style={{ color: '#0F1720' }}
          >
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                p: ({ children }) => <p className="mt-3 first:mt-0">{children}</p>,
                strong: ({ children }) => <>{children}</>,
                em: ({ children }) => <>{children}</>,
                ul: ({ children }) => <ul className="mt-3 list-disc pl-6 space-y-1">{children}</ul>,
                ol: ({ children }) => <ol className="mt-3 list-decimal pl-6 space-y-1">{children}</ol>,
                li: ({ children }) => <li>{children}</li>,
                code: ({ children }) => (
                  <code className="px-1 py-0.5 rounded bg-gray-100 text-[0.9em] font-mono">{children}</code>
                ),
                pre: ({ children }) => (
                  <pre className="mt-3 p-3 rounded-lg bg-gray-100 text-sm font-mono overflow-x-auto">{children}</pre>
                ),
                a: ({ href, children }) => (
                  <a href={href} target="_blank" rel="noopener noreferrer" className="text-purple-600 underline">
                    {children}
                  </a>
                ),
              }}
            >
              {content}
            </ReactMarkdown>
          </div>

          {/* Timestamp */}
          {timestamp && (
            <p className="text-xs text-gray-400 mt-3">
              {timestamp}
            </p>
          )}
        </div>
      </div>
    </motion.div>
  );
}

export const ChatMessage = memo(ChatMessageImpl);

/**
 * TypingIndicator - Show when AI is generating a response
 */
export function TypingIndicator() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.3 }}
      className="px-6 py-6"
      style={{ background: 'rgba(108, 0, 255, 0.02)' }}
    >
      <div className="max-w-4xl mx-auto flex gap-4">
        {/* Avatar */}
        <div 
          className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
          style={{
            background: 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 100%)',
            boxShadow: '0 4px 12px rgba(108, 0, 255, 0.25)',
          }}
        >
          <Sparkles className="w-4 h-4 text-white" />
        </div>

        {/* Typing animation */}
        <div className="flex-1">
          <p className="text-xs font-semibold mb-3 uppercase tracking-wider" style={{ color: '#6C00FF' }}>
            ALEX
          </p>
          <div className="flex gap-1.5">
            {[0, 1, 2].map((i) => (
              <motion.div
                key={i}
                className="w-2.5 h-2.5 rounded-full"
                style={{ background: '#6C00FF' }}
                animate={{
                  scale: [1, 1.2, 1],
                  opacity: [0.4, 1, 0.4],
                }}
                transition={{
                  duration: 1,
                  repeat: Infinity,
                  delay: i * 0.2,
                  ease: 'easeInOut',
                }}
              />
            ))}
          </div>
        </div>
      </div>
    </motion.div>
  );
}
