"use client";

import { useState } from 'react';
import { motion } from 'framer-motion';

interface PremiumActionCardProps {
  title: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
  onClick: () => void;
  className?: string;
}

/**
 * PremiumActionCard - Apple-like action card with premium styling
 */
export function PremiumActionCard({ title, description, icon: Icon, onClick, className = '' }: PremiumActionCardProps) {
  const [isHovered, setIsHovered] = useState(false);

  return (
    <motion.button
      onClick={onClick}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      whileHover={{ 
        y: -6, 
        scale: 1.02,
      }}
      whileTap={{ scale: 0.98 }}
      transition={{ duration: 0.2, ease: [0.2, 0.9, 0.2, 1] }}
      className={`group relative w-full rounded-3xl p-10 flex flex-col items-center justify-center text-center min-h-[280px] overflow-hidden cursor-pointer ${className}`}
      style={{
        background: 'linear-gradient(145deg, #ffffff 0%, #f8f9fc 100%)',
        boxShadow: isHovered 
          ? '0 25px 50px -12px rgba(108, 0, 255, 0.25), 0 0 0 1px rgba(108, 0, 255, 0.1), inset 0 1px 0 rgba(255,255,255,0.8)'
          : '0 10px 40px -10px rgba(0, 0, 0, 0.1), 0 0 0 1px rgba(0, 0, 0, 0.05), inset 0 1px 0 rgba(255,255,255,0.8)',
        transition: 'box-shadow 0.3s ease',
      }}
    >
      {/* Subtle inner glow */}
      <div 
        className="absolute inset-0 rounded-3xl opacity-0 group-hover:opacity-100 transition-opacity duration-300"
        style={{
          background: 'radial-gradient(circle at 50% 0%, rgba(108, 0, 255, 0.08) 0%, transparent 60%)',
        }}
      />
      
      {/* Icon container with glow effect */}
      <motion.div 
        animate={{ 
          scale: isHovered ? 1.1 : 1,
          rotate: isHovered ? [0, -3, 3, 0] : 0,
        }}
        transition={{ duration: 0.3 }}
        className="relative mb-6 z-10"
      >
        {/* Glow behind icon */}
        <div 
          className="absolute inset-0 blur-xl opacity-0 group-hover:opacity-60 transition-opacity duration-300"
          style={{
            background: 'radial-gradient(circle, rgba(108, 0, 255, 0.6) 0%, transparent 70%)',
            transform: 'scale(1.5)',
          }}
        />
        <div 
          className="relative w-20 h-20 rounded-2xl flex items-center justify-center"
          style={{
            background: 'linear-gradient(135deg, #6C00FF 0%, #4A00B3 100%)',
            boxShadow: isHovered 
              ? '0 15px 30px -5px rgba(108, 0, 255, 0.5), inset 0 1px 0 rgba(255,255,255,0.2)'
              : '0 8px 20px -5px rgba(108, 0, 255, 0.35), inset 0 1px 0 rgba(255,255,255,0.2)',
          }}
        >
          <Icon className="w-10 h-10 text-white" />
        </div>
      </motion.div>
      
      {/* Title */}
      <h3 
        className="text-xl font-semibold z-10 transition-colors duration-200"
        style={{ color: isHovered ? '#6C00FF' : '#0F1720' }}
      >
        {title}
      </h3>

      {/* Subtle description on hover */}
      <motion.p
        initial={{ opacity: 0, y: 5 }}
        animate={{ opacity: isHovered ? 0.7 : 0, y: isHovered ? 0 : 5 }}
        transition={{ duration: 0.2 }}
        className="text-sm text-gray-500 mt-2 z-10"
      >
        {description}
      </motion.p>
    </motion.button>
  );
}
