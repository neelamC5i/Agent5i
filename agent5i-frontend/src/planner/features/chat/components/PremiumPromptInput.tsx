"use client";

import { useRef, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Send, Loader2 } from 'lucide-react';

interface PremiumPromptInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  placeholder?: string;
  disabled?: boolean;
  isLoading?: boolean;
}

/**
 * PremiumPromptInput - ChatGPT/Gemini-style input with auto-resize and smooth animations
 */
export function PremiumPromptInput({ 
  value, 
  onChange, 
  onSubmit, 
  placeholder = "Enter prompt...",
  disabled = false,
  isLoading = false,
}: PremiumPromptInputProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const [isFocused, setIsFocused] = useState(false);
  const [hasOverflow, setHasOverflow] = useState(false);

  // Auto-resize textarea based on content
  useEffect(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      const newHeight = Math.min(textarea.scrollHeight, 200);
      textarea.style.height = `${newHeight}px`;
      
      // Check if content overflows
      setHasOverflow(textarea.scrollHeight > 200);
    }
  }, [value]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (value.trim() && !disabled && !isLoading) {
        onSubmit();
      }
    }
  };

  const handleSubmit = () => {
    if (value.trim() && !disabled && !isLoading) {
      onSubmit();
    }
  };

  return (
    <div className="p-4">
      <motion.div 
        className="relative"
        animate={{ 
          boxShadow: isFocused 
            ? '0 8px 40px -8px rgba(108, 0, 255, 0.15)' 
            : '0 4px 24px -4px rgba(0, 0, 0, 0.08)',
        }}
        transition={{ duration: 0.2 }}
        style={{ borderRadius: '20px' }}
      >
        {/* Textarea */}
        <textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          onFocus={() => setIsFocused(true)}
          onBlur={() => setIsFocused(false)}
          placeholder={placeholder}
          disabled={disabled || isLoading}
          rows={1}
          className="w-full resize-none rounded-[20px] py-4 text-base outline-none transition-all duration-200 disabled:opacity-60 disabled:cursor-not-allowed"
          style={{
            background: 'white',
            border: isFocused ? '2px solid #6C00FF' : '2px solid #E5E7EB',
            color: '#0F1720',
            maxHeight: '200px',
            lineHeight: '1.5',
            overflowY: hasOverflow ? 'auto' : 'hidden',
            paddingLeft: '24px',
            paddingRight: hasOverflow ? '76px' : '64px',
          }}
        />

        {/* Send Button */}
        <motion.button
          onClick={handleSubmit}
          disabled={!value.trim() || disabled || isLoading}
          whileHover={{ scale: value.trim() && !disabled && !isLoading ? 1.05 : 1 }}
          whileTap={{ scale: value.trim() && !disabled && !isLoading ? 0.95 : 1 }}
          className="absolute right-5 bottom-4 w-10 h-10 rounded-xl flex items-center justify-center transition-all duration-200 disabled:opacity-40 disabled:cursor-not-allowed"
          style={{
            background: value.trim() && !disabled && !isLoading
              ? 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 100%)'
              : '#E5E7EB',
            boxShadow: value.trim() && !disabled && !isLoading
              ? '0 4px 12px rgba(108, 0, 255, 0.3)'
              : 'none',
          }}
        >
          {isLoading ? (
            <Loader2 className="w-5 h-5 text-white animate-spin" />
          ) : (
            <Send className="w-5 h-5 text-white" />
          )}
        </motion.button>
      </motion.div>
      {/* Helper text */}
      <p className="text-xs text-gray-400 text-center mt-3">
        Press Enter to send, Shift + Enter for new line
      </p>
    </div>
  );
}
