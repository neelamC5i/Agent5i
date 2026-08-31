"use client";

import React from 'react';
import {
  ArrowLeft,
  Undo2,
  Redo2,
  CheckCircle,
  RotateCcw,
  Save,
  X,
  Loader2,
} from 'lucide-react';

export interface EditorHeaderProps {
  isDirty: boolean;
  isSaving: boolean;
  isNewProcess: boolean;
  currentProcessId: string | undefined;
  domain: string | null | undefined;
  chartId: string | null;
  canUndo: boolean;
  canRedo: boolean;
  lastCommandDescription: string | null;
  onUndo: () => void;
  onRedo: () => void;
  onValidate: () => void;
  onRevert: () => void;
  onSave: () => void;
  onClose: () => void;
}

/**
 * Pure presentational toolbar; decisions still live in the parent page,
 * which forwards click handlers in.
 */
export const EditorHeader: React.FC<EditorHeaderProps> = ({
  isDirty,
  isSaving,
  isNewProcess,
  currentProcessId,
  domain,
  chartId,
  canUndo,
  canRedo,
  lastCommandDescription,
  onUndo,
  onRedo,
  onValidate,
  onRevert,
  onSave,
  onClose,
}) => {
  return (
    <div className="bg-white border-b border-gray-200 px-4 py-3 flex items-center justify-between shadow-sm">
      <div className="flex items-center gap-4">
        <button
          onClick={onClose}
          className="p-2 hover:bg-gray-100 rounded-lg transition"
          title="Back"
        >
          <ArrowLeft size={20} />
        </button>
        <div>
          <h1 className="text-lg font-semibold text-gray-800">
            Process Map Editor
            {isDirty && <span className="text-orange-500 ml-2">*</span>}
          </h1>
          <p className="text-xs text-gray-500">
            {isNewProcess ? 'New Process' : `Editing: ${currentProcessId}`}
            {domain && (
              <span className="ml-2 text-gray-400">
                · Editing in:{' '}
                <span className="font-medium text-gray-600">{domain}</span>
              </span>
            )}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <div className="flex items-center gap-1 mr-2">
          <button
            onClick={onUndo}
            disabled={!canUndo}
            className={`p-2 rounded-lg transition ${
              canUndo
                ? 'hover:bg-gray-100 text-gray-700'
                : 'text-gray-300 cursor-not-allowed'
            }`}
            title={`Undo${lastCommandDescription ? `: ${lastCommandDescription}` : ''} (Ctrl+Z)`}
          >
            <Undo2 size={18} />
          </button>
          <button
            onClick={onRedo}
            disabled={!canRedo}
            className={`p-2 rounded-lg transition ${
              canRedo
                ? 'hover:bg-gray-100 text-gray-700'
                : 'text-gray-300 cursor-not-allowed'
            }`}
            title="Redo (Ctrl+Y)"
          >
            <Redo2 size={18} />
          </button>
        </div>

        <button
          onClick={onValidate}
          className="flex items-center gap-2 px-3 py-2 bg-gray-100 hover:bg-gray-200 rounded-lg transition"
          title="Validate process"
        >
          <CheckCircle size={18} />
          <span className="text-sm">Validate</span>
        </button>

        {chartId && (
          <button
            onClick={onRevert}
            disabled={isSaving}
            className="flex items-center gap-2 px-3 py-2 bg-orange-100 hover:bg-orange-200 text-orange-700 rounded-lg transition"
            title="Revert to original AI-generated version"
          >
            <RotateCcw size={18} />
            <span className="text-sm">Revert</span>
          </button>
        )}

        {/* Disabled until there are actual changes - saving a clean graph
            wastes a roundtrip and silently bumps the version. */}
        <button
          onClick={onSave}
          disabled={isSaving || !isDirty}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg transition ${
            isDirty && !isSaving
              ? 'bg-blue-500 hover:bg-blue-600 text-white'
              : 'bg-gray-200 text-gray-500 cursor-not-allowed'
          }`}
          title={!isDirty ? 'No changes to save' : undefined}
        >
          {isSaving ? (
            <Loader2 size={18} className="animate-spin" />
          ) : (
            <Save size={18} />
          )}
          <span className="text-sm">{isSaving ? 'Saving...' : 'Save'}</span>
        </button>

        <button
          onClick={onClose}
          className="p-2 hover:bg-gray-100 rounded-lg transition"
          title="Close editor"
        >
          <X size={20} />
        </button>
      </div>
    </div>
  );
};

export default EditorHeader;
