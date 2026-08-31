"use client";

/**
 * ChatContextBoundary
 * 
 * Contract:
 * - Reads: currentProcess, viewMode (from chat store)
 * - Writes: clearSession() on recovery only
 * - Side effects: console.error logging, window.location.reload on recovery
 * - Returns: children (valid state) | ErrorUI (invalid state)
 * 
 * Validates critical state invariants:
 * 1. View mode must match available data (process)
 * 2. Process structure must be valid arrays
 * 
 * This is NOT for normal errors - only "impossible" states from:
 * - sessionStorage corruption
 * - navigation state issues
 * - schema evolution
 * - partial deploys
 */

import React from 'react';
import { useChatStore } from '@/planner/features/chat/store/chatStore';
import { AlertTriangle } from 'lucide-react';

interface Props {
  children: React.ReactNode;
}

/**
 * Validates chat store state for invariant violations
 */
function validateChatState(state: {
  currentProcess: any;
  viewMode: string;
}): string | null {
  const { currentProcess, viewMode } = state;

  // Invariant 1: View mode must have backing data
  if (viewMode === 'process' && !currentProcess) {
    return 'Process view selected but no process';
  }

  // Invariant 2: Structure validation (catches schema corruption)
  if (currentProcess) {
    if (!Array.isArray(currentProcess.nodes)) {
      return 'Process data is corrupted: nodes is not an array';
    }
    if (!Array.isArray(currentProcess.edges)) {
      return 'Process data is corrupted: edges is not an array';
    }
  }

  return null;
}

export const ChatContextBoundary: React.FC<Props> = ({ children }) => {
  const currentProcess = useChatStore((state) => state.currentProcess);
  const viewMode = useChatStore((state) => state.viewMode);
  const clearSession = useChatStore((state) => state.clearSession);

  const fatalError = validateChatState({
    currentProcess,
    viewMode,
  });

  if (fatalError) {
    console.error('[ChatContextBoundary] Fatal state mismatch:', fatalError, {
      currentProcess: currentProcess ? {
        hasNodes: Array.isArray(currentProcess.nodes),
        nodeCount: currentProcess.nodes?.length,
        hasEdges: Array.isArray(currentProcess.edges),
        edgeCount: currentProcess.edges?.length,
      } : null,
      viewMode,
    });

    return (
      <div className="h-[calc(100vh-56px)] flex flex-col items-center justify-center bg-gray-50 text-center px-6">
        <div className="max-w-md">
          {/* Error Icon */}
          <div className="w-16 h-16 mx-auto mb-6 rounded-full bg-red-100 flex items-center justify-center">
            <AlertTriangle className="w-8 h-8 text-red-600" />
          </div>

          {/* Error Message */}
          <h1 className="text-xl font-bold text-gray-900 mb-2">
            Something went wrong
          </h1>
          <p className="text-gray-600 mb-6">
            Your chat session got into an invalid state. This can happen after updates or when returning from another page.
          </p>

          {/* Dev Mode: Show error details */}
          {process.env.NODE_ENV === 'development' && (
            <div className="mb-6 p-3 bg-red-50 border border-red-200 rounded-lg text-left">
              <p className="text-xs font-mono text-red-700 break-words">
                {fatalError}
              </p>
            </div>
          )}

          {/* Recovery Button */}
          <button
            onClick={() => {
              clearSession();
              window.location.reload();
            }}
            className="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg transition-colors"
          >
            Reset Session & Start Fresh
          </button>

          {/* Help Text */}
          <p className="mt-4 text-xs text-gray-500">
            This will clear your current conversation and start a new session.
          </p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
};

export default ChatContextBoundary;
