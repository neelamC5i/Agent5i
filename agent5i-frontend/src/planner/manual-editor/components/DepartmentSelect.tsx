"use client";

import React from 'react';

import { CUSTOM_LANE_SENTINEL } from '../hooks/useNodeEditFormState';

export interface DepartmentSelectProps {
  laneOptions: string[];
  selectValue: string;
  customValue: string;
  customError: boolean;
  onSelectChange: (v: string) => void;
  onCustomChange: (v: string) => void;
  /** Submit (Enter) handler - usually wired to commit(). */
  onSubmitKey?: () => void;
  /** Cancel (Escape) handler - usually wired to cancel(). */
  onEscapeKey?: () => void;
}

/**
 * Department / swimlane picker shared by the Task and Decision editors.
 * Pure presentational - all state lives in `useNodeEditFormState`.
 */
const DepartmentSelect: React.FC<DepartmentSelectProps> = ({
  laneOptions,
  selectValue,
  customValue,
  customError,
  onSelectChange,
  onCustomChange,
  onSubmitKey,
  onEscapeKey,
}) => {
  return (
    <>
      <label className="text-[10px] font-semibold text-gray-600 uppercase tracking-wide">
        Department
      </label>
      <select
        value={selectValue}
        onChange={(e) => onSelectChange(e.target.value)}
        className="w-full text-xs border border-gray-300 rounded px-2 py-1 bg-white"
      >
        <option value="">— Unassigned —</option>
        {laneOptions.map((name) => (
          <option key={name} value={name}>
            {name}
          </option>
        ))}
        <option value={CUSTOM_LANE_SENTINEL}>+ New department…</option>
      </select>
      {selectValue === CUSTOM_LANE_SENTINEL && (
        <>
          <input
            type="text"
            value={customValue}
            onChange={(e) => onCustomChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') onEscapeKey?.();
              if (e.key === 'Enter') onSubmitKey?.();
            }}
            className={`w-full text-xs border rounded px-2 py-1 ${
              customError ? 'border-red-500 bg-red-50' : 'border-gray-300'
            }`}
            placeholder="New department name"
            maxLength={64}
            autoFocus
          />
          {customError && (
            <span className="text-[10px] text-red-600">
              Department name required
            </span>
          )}
        </>
      )}
    </>
  );
};

export default DepartmentSelect;
