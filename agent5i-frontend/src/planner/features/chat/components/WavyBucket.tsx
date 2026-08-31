"use client";

import React, { useState } from 'react';

interface WavyBucketProps {
  progress: number; // 0-100
  label: string;
}

const colorSchemes = {
  gray: {
    water: '#9CA3AF',
    waterLight: '#D1D5DB',
    waterMid: '#B0B5BD',
    waterDark: '#6B7280',
    bg: 'rgba(156, 163, 175, 0.08)',
    border: 'rgba(156, 163, 175, 0.25)',
    text: '#4B5563',
  },
  amber: {
    water: '#F59E0B',
    waterLight: '#FCD34D',
    waterMid: '#FBBF24',
    waterDark: '#D97706',
    bg: 'rgba(245, 158, 11, 0.08)',
    border: 'rgba(245, 158, 11, 0.25)',
    text: '#B45309',
  },
  green: {
    water: '#10B981',
    waterLight: '#6EE7B7',
    waterMid: '#34D399',
    waterDark: '#059669',
    bg: 'rgba(16, 185, 129, 0.08)',
    border: 'rgba(16, 185, 129, 0.25)',
    text: '#047857',
  },
};

/**
 * WavyBucket - A visual bucket with wavy water fill for light backgrounds
 * Color is automatically determined by progress:
 * - 0-33%: Gray (empty/waiting)
 * - 34-66%: Amber (progressing)
 * - 67-100%: Green (complete)
 */
export function WavyBucket({ progress, label }: WavyBucketProps) {
  const clampedProgress = Math.min(100, Math.max(0, progress));
  
  // Determine color based on progress
  const getColorByProgress = (prog: number): 'gray' | 'amber' | 'green' => {
    if (prog <= 33) return 'gray';
    if (prog <= 66) return 'amber';
    return 'green';
  };
  
  const color = getColorByProgress(clampedProgress);
  const scheme = colorSchemes[color];

  return (
    <div className="flex flex-col items-center gap-1">
      {/* Label above bucket */}
      <p className="text-[10px] font-semibold uppercase tracking-wide" style={{ color: scheme.text }}>
        {label}
      </p>
      
      {/* Bucket container */}
      <div
        className="relative overflow-hidden"
        style={{
          width: 44,
          height: 48,
          borderRadius: '6px 6px 12px 12px',
          background: scheme.bg,
          border: `1.5px solid ${scheme.border}`,
          boxShadow: '0 2px 6px rgba(0,0,0,0.06)',
        }}
      >
        {/* Water container */}
        <div
          className="absolute bottom-0 left-0 right-0 overflow-hidden"
          style={{
            height: `${clampedProgress}%`,
            transition: 'height 0.8s cubic-bezier(0.4, 0, 0.2, 1)',
          }}
        >
          {/* Static wavy water using SVG */}
          <svg
            className="absolute inset-0 w-full h-full"
            viewBox="0 0 44 100"
            preserveAspectRatio="none"
          >
            <defs>
              <linearGradient id={`waterGrad-${color}`} x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stopColor={scheme.waterLight} stopOpacity={0.9} />
                <stop offset="30%" stopColor={scheme.waterMid} />
                <stop offset="100%" stopColor={scheme.waterDark} />
              </linearGradient>
            </defs>
            
            {/* Back wave layer */}
            <path
              d="M0,12 Q5.5,6 11,12 T22,12 T33,12 T44,12 L44,100 L0,100 Z"
              fill={scheme.waterDark}
              opacity={0.4}
            />
            
            {/* Main wave layer */}
            <path
              d="M0,8 Q7,2 14,8 T28,8 T44,8 L44,100 L0,100 Z"
              fill={`url(#waterGrad-${color})`}
            />
            
            {/* Top highlight */}
            <path
              d="M0,6 Q6,1 12,6 T24,6 T36,6 T44,6 L44,12 Q36,8 28,12 T14,12 T0,12 Z"
              fill="rgba(255,255,255,0.35)"
            />
          </svg>
        </div>
        
        {/* Glass reflection */}
        <div
          className="absolute inset-0 pointer-events-none"
          style={{
            background: 'linear-gradient(135deg, rgba(255,255,255,0.4) 0%, transparent 40%)',
            borderRadius: '4px 4px 10px 10px',
          }}
        />
        
        {/* Empty state */}
        {clampedProgress === 0 && (
          <div className="absolute inset-0 flex items-center justify-center">
            <div 
              className="w-4 h-4 rounded-full border border-dashed flex items-center justify-center"
              style={{ borderColor: scheme.border }}
            >
              <span className="text-[8px]" style={{ color: scheme.border }}>0</span>
            </div>
          </div>
        )}
      </div>
      
      {/* Progress percentage */}
      <span 
        className="text-[10px] font-bold"
        style={{ color: clampedProgress > 0 ? scheme.text : '#9CA3AF' }}
      >
        {Math.round(clampedProgress)}%
      </span>
    </div>
  );
}

/**
 * BucketRow - Display three buckets in a row
 */
interface BucketRowProps {
  intentProgress: number;
  processProgress: number;
  dependenciesProgress: number;
}

export function BucketRow({ intentProgress, processProgress, dependenciesProgress }: BucketRowProps) {
  const [showTooltip, setShowTooltip] = useState(false);

  return (
    <div className="relative flex items-center gap-2">
      {/* Info Icon with Tooltip */}
      <div className="relative flex items-center">
        <button
          onMouseEnter={() => setShowTooltip(true)}
          onMouseLeave={() => setShowTooltip(false)}
          className="w-4 h-4 rounded-full flex items-center justify-center transition-all cursor-help text-gray-400 hover:text-gray-600 hover:bg-gray-50"
          aria-label="Progress tracker information"
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 14 14"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <circle cx="7" cy="7" r="6" stroke="currentColor" strokeWidth="1.2" />
            <path
              d="M7 9.5V6.5M7 4.5V4.5"
              stroke="currentColor"
              strokeWidth="1.2"
              strokeLinecap="round"
            />
          </svg>
        </button>

        {/* Tooltip */}
        {showTooltip && (
          <div
            className="absolute left-0 top-6 z-50 w-64 bg-white border border-gray-200 rounded-lg shadow-2xl p-3.5"
            style={{ pointerEvents: 'none' }}
          >
            <div className="space-y-2">
              <div className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 flex-shrink-0"></div>
                <div>
                  <div className="font-semibold text-gray-900 text-xs">Intent</div>
                  <div className="text-gray-600 text-[11px] leading-relaxed">Define what you want to do</div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-amber-500 mt-1.5 flex-shrink-0"></div>
                <div>
                  <div className="font-semibold text-gray-900 text-xs">Process</div>
                  <div className="text-gray-600 text-[11px] leading-relaxed">Describe how it works step by step</div>
                </div>
              </div>
              <div className="flex items-start gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-green-500 mt-1.5 flex-shrink-0"></div>
                <div>
                  <div className="font-semibold text-gray-900 text-xs">Dependencies</div>
                  <div className="text-gray-600 text-[11px] leading-relaxed">Add integrations, handoffs, and constraints</div>
                </div>
              </div>
            </div>
            {/* Tooltip arrow */}
            <div
              className="absolute -top-1 left-2 w-2 h-2 bg-white border-l border-t border-gray-200 transform rotate-45"
            ></div>
          </div>
        )}
      </div>

      {/* Buckets */}
      <div className="flex items-start gap-5">
        <WavyBucket progress={intentProgress} label="Intent" />
        <WavyBucket progress={processProgress} label="Process" />
        <WavyBucket progress={dependenciesProgress} label="Dependencies" />
      </div>
    </div>
  );
}

export default WavyBucket;
