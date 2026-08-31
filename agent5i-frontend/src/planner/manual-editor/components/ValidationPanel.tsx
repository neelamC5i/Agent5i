"use client";

import React from 'react';
import { CheckCircle, X } from 'lucide-react';
import type { ValidationResult } from '@/planner/shared/types/draftGraph';

export interface ValidationPanelProps {
  result: ValidationResult;
  onClose: () => void;
}

/**
 * Right-anchored validation panel. Pure presentational - the parent owns
 * visibility.
 */
export const ValidationPanel: React.FC<ValidationPanelProps> = ({ result, onClose }) => (
  <div className="fixed top-20 right-4 w-96 max-w-md bg-white rounded-lg shadow-xl border border-gray-200 overflow-hidden z-50">
    <div className="px-4 py-3 bg-gray-50 border-b border-gray-200 flex items-center justify-between">
      <h3 className="font-semibold text-gray-800">Validation Results</h3>
      <button onClick={onClose} className="p-1 hover:bg-gray-200 rounded">
        <X size={16} />
      </button>
    </div>
    <div className="p-4 max-h-64 overflow-y-auto">
      {result.issues.length === 0 ? (
        <div className="flex items-center gap-2 text-green-600">
          <CheckCircle size={20} />
          <span>Process is valid!</span>
        </div>
      ) : (
        <div className="space-y-2">
          {result.issues.map((issue, idx) => (
            <div
              key={idx}
              className={`p-2 rounded text-sm ${
                issue.type === 'error'
                  ? 'bg-red-50 text-red-700 border border-red-200'
                  : issue.type === 'warning'
                    ? 'bg-yellow-50 text-yellow-700 border border-yellow-200'
                    : 'bg-blue-50 text-blue-700 border border-blue-200'
              }`}
            >
              <span className="font-medium capitalize">{issue.type}:</span> {issue.message}
            </div>
          ))}
        </div>
      )}
    </div>
  </div>
);

export default ValidationPanel;
