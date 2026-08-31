"use client";

import React from 'react';

export interface ChipSelectorProps {
  items: string[];
  selected: string[];
  onChange: (selected: string[]) => void;
  columns?: 2 | 3 | 4;
  disabled?: boolean;
}

const GRID_COLS: Record<number, string> = {
  2: 'grid-cols-2',
  3: 'grid-cols-3',
  4: 'grid-cols-4',
};

export function ChipSelector({
  items,
  selected,
  onChange,
  columns = 3,
  disabled = false,
}: ChipSelectorProps) {
  const toggle = (item: string) => {
    if (disabled) return;
    onChange(
      selected.includes(item)
        ? selected.filter((v) => v !== item)
        : [...selected, item],
    );
  };

  return (
    <div className={`grid ${GRID_COLS[columns]} gap-2`}>
      {items.map((item) => {
        const isSelected = selected.includes(item);
        return (
          <button
            key={item}
            type="button"
            onClick={() => toggle(item)}
            disabled={disabled}
            className={`text-sm px-3 py-2 rounded-md border transition-colors ${
              isSelected
                ? 'border-primary-500 bg-primary-500 text-white'
                : 'border-gray-200 bg-white text-gray-700 hover:border-gray-300'
            } ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
          >
            {item}
          </button>
        );
      })}
    </div>
  );
}
