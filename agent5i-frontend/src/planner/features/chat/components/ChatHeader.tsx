"use client";

/**
 * ChatHeader Component
 * 
 * Header with back button, title, bucket progress indicators, and action buttons.
 * Extracted from ChatWithAI to improve maintainability.
 */

import React from 'react';
import { ArrowLeft, Download, Edit, Save } from 'lucide-react';
import { BucketRow } from './WavyBucket';
import { BucketProgress, ChatProcessData } from '@/planner/shared/types/chat';

interface ChatHeaderProps {
  onBack: () => void;
  currentProcess: ChatProcessData | null;
  hasMessages: boolean;
  bucketProgress: BucketProgress;
  onEdit: () => void;
  onExport: () => void;
  onSave: () => void;
}

export const ChatHeader: React.FC<ChatHeaderProps> = ({
  onBack,
  currentProcess,
  hasMessages,
  bucketProgress,
  onEdit,
  onExport,
  onSave,
}) => {
  const { intentProgress, processProgress, dependenciesProgress } = bucketProgress;

  return (
    <div className="bg-white border-b border-gray-200 px-5 py-3">
      <div className="flex items-center justify-between gap-6">
        {/* Left side - Back button and title */}
        <div className="flex items-center gap-4">
          <button
            onClick={onBack}
            className="p-1.5 hover:bg-gray-100 rounded-lg transition-colors text-gray-500 hover:text-gray-700"
            aria-label="Go back"
          >
            <ArrowLeft size={18} />
          </button>
          <div>
            <h1 className="text-lg font-bold text-gray-900">Chat with Alex</h1>
            <p className="text-gray-500 text-xs">
              Turn intent, process and dependencies into outcomes.
            </p>
          </div>
        </div>

        {/* Right side - Intelligence Buckets and Actions */}
        <div className="flex items-center gap-6">
          <BucketRow
            intentProgress={intentProgress}
            processProgress={processProgress}
            dependenciesProgress={dependenciesProgress}
          />

          <div className="flex items-center gap-2">
            {currentProcess && (
              <>
                <button
                  onClick={onEdit}
                  className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white text-xs rounded-lg transition-colors flex items-center gap-1.5"
                >
                  <Edit size={12} />
                  Edit
                </button>
                <button
                  onClick={onExport}
                  className="px-3 py-1.5 bg-gray-600 hover:bg-gray-700 text-white text-xs rounded-lg transition-colors flex items-center gap-1.5"
                >
                  <Download size={12} />
                  Export
                </button>
              </>
            )}
            {hasMessages && (
              <button
                onClick={onSave}
                className="px-3 py-1.5 bg-green-600 hover:bg-green-700 text-white text-xs rounded-lg transition-colors flex items-center gap-1.5"
              >
                <Save size={12} />
                Save
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatHeader;
