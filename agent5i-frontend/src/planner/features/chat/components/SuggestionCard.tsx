"use client";

import { useState } from 'react';
import { motion } from 'framer-motion';
import { Sparkles } from 'lucide-react';

interface SuggestionCardProps {
  title: string;
  description?: string;
  onClick: (text: string) => void;
  icon?: React.ComponentType<{ className?: string; style?: React.CSSProperties }>;
}

/**
 * SuggestionCard - Premium suggestion cards for AI prompts
 */
export function SuggestionCard({ 
  title, 
  description, 
  onClick,
  icon: Icon = Sparkles,
}: SuggestionCardProps) {
  const [isHovered, setIsHovered] = useState(false);

  return (
    <motion.button
      onClick={() => onClick(title)}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      whileHover={{ y: -4, scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      transition={{ duration: 0.2, ease: [0.2, 0.9, 0.2, 1] }}
      className="w-full text-left p-6 rounded-2xl transition-all duration-200"
      style={{
        background: 'linear-gradient(145deg, #FFFFFF 0%, #F8F9FC 100%)',
        border: isHovered ? '2px solid rgba(108, 0, 255, 0.3)' : '2px solid rgba(0, 0, 0, 0.06)',
        boxShadow: isHovered 
          ? '0 16px 48px -8px rgba(108, 0, 255, 0.18)'
          : '0 4px 20px -4px rgba(0, 0, 0, 0.08)',
      }}
    >
      {/* Icon */}
      <motion.div
        animate={{ scale: isHovered ? 1.1 : 1 }}
        transition={{ duration: 0.2 }}
        className="w-10 h-10 rounded-xl flex items-center justify-center mb-4"
        style={{
          background: isHovered 
            ? 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 100%)'
            : 'rgba(108, 0, 255, 0.08)',
        }}
      >
        <Icon 
          className="w-5 h-5 transition-colors duration-200" 
          style={{ color: isHovered ? 'white' : '#6C00FF' }}
        />
      </motion.div>

      {/* Title */}
      <h3 
        className="text-base font-semibold mb-2 transition-colors duration-200"
        style={{ color: isHovered ? '#6C00FF' : '#0F1720' }}
      >
        {title}
      </h3>

      {/* Description */}
      {description && (
        <p className="text-sm text-gray-500 leading-relaxed">
          {description}
        </p>
      )}

      {/* Click hint */}
      <motion.p
        initial={{ opacity: 0, y: 5 }}
        animate={{ opacity: isHovered ? 1 : 0, y: isHovered ? 0 : 5 }}
        transition={{ duration: 0.15 }}
        className="text-xs text-gray-400 mt-3"
      >
        Click to use this prompt
      </motion.p>
    </motion.button>
  );
}
