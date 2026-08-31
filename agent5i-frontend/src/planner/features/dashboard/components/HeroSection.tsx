"use client";

import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

interface HeroSectionProps {
  userName?: string;
  className?: string;
}

const primaryPhrases = [
  'Build process Workflows',
  'Edit previous processes',
  'Automate repetitive tasks',
  'Design approval flows',
];

/**
 * HeroSection - Premium hero with animated text carousel
 */
export function HeroSection({ userName = 'there', className = '' }: HeroSectionProps) {
  const [primaryIndex, setPrimaryIndex] = useState(0);

  // Rotate primary phrases every 10 seconds
  useEffect(() => {
    const interval = setInterval(() => {
      setPrimaryIndex((prev) => (prev + 1) % primaryPhrases.length);
    }, 10000);

    return () => clearInterval(interval);
  }, []);

  return (
    <motion.div 
      initial={{ opacity: 0, y: -30 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: [0.2, 0.9, 0.2, 1] }}
      className={`text-center mb-16 px-4 ${className}`}
    >
      {/* Greeting */}
      <motion.p
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.2 }}
        className="text-base md:text-lg lg:text-xl mb-3 max-w-2xl mx-auto"
        style={{ color: '#6B7280' }}
      >
        Hi {userName}, What do you want to do today?
      </motion.p>

      {/* Primary rotating text */}
      <div className="min-h-[90px] md:min-h-[100px] flex items-center justify-center px-4">
        <AnimatePresence mode="wait">
          <motion.h1
            key={primaryIndex}
            initial={{ opacity: 0, y: 40, filter: 'blur(8px)' }}
            animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
            exit={{ opacity: 0, y: -40, filter: 'blur(8px)' }}
            transition={{ duration: 0.5, ease: [0.2, 0.9, 0.2, 1] }}
            className="text-3xl md:text-5xl font-bold tracking-tight"
            style={{ 
              background: 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 50%, #4A00B3 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
              backgroundClip: 'text',
            }}
          >
            {primaryPhrases[primaryIndex]}
          </motion.h1>
        </AnimatePresence>
      </div>

      {/* Progress dots */}
      <div className="flex justify-center gap-2 mt-4">
        {primaryPhrases.map((_, index) => (
          <motion.button
            key={index}
            onClick={() => setPrimaryIndex(index)}
            className="w-2 h-2 rounded-full transition-all duration-300 cursor-pointer hover:scale-125"
            style={{
              background: index === primaryIndex ? '#6C00FF' : '#E5E7EB',
              transform: index === primaryIndex ? 'scale(1.3)' : 'scale(1)',
            }}
            aria-label={`Go to phrase ${index + 1}`}
          />
        ))}
      </div>
    </motion.div>
  );
}
