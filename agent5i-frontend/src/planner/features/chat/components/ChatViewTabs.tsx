"use client";

/**
 * ChatViewTabs Component
 * 
 * Tab navigation for switching between chat and process views.
 * Only visible when a process exists.
 */

import React from 'react';
import { MessageSquare, TrendingUp } from 'lucide-react';
import { ViewMode, ChatProcessData } from '@/planner/shared/types/chat';

interface ChatViewTabsProps {
  currentProcess: ChatProcessData | null;
  viewMode: ViewMode;
  onViewModeChange: (mode: ViewMode) => void;
}

interface TabConfig {
  id: ViewMode;
  label: string;
  icon: React.ReactNode;
}

const tabs: TabConfig[] = [
  { id: 'chat', label: 'Chat', icon: <MessageSquare size={16} /> },
  { id: 'process', label: 'Process Map', icon: <TrendingUp size={16} /> },
];

export const ChatViewTabs: React.FC<ChatViewTabsProps> = ({
  currentProcess,
  viewMode,
  onViewModeChange,
}) => {
  // Only show tabs when there's a process
  if (!currentProcess) return null;

  return (
    <div className="bg-white border-b border-gray-200 px-4 flex items-center gap-2">
      {tabs.map((tab) => {
        const isActive = viewMode === tab.id;
        
        return (
          <button
            key={tab.id}
            onClick={() => onViewModeChange(tab.id)}
            className={`px-4 py-3 flex items-center gap-2 border-b-2 transition-colors ${
              isActive
                ? 'border-blue-600 text-blue-600'
                : 'border-transparent text-gray-600 hover:text-gray-900'
            }`}
          >
            {tab.icon}
            {tab.label}
          </button>
        );
      })}
    </div>
  );
};

export default ChatViewTabs;
