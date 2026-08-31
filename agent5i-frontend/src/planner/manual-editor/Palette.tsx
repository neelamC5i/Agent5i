"use client";

/** Drag-and-drop palette of node types, sourced from `node-registry`. */

import React, { useCallback } from 'react';

import { NODE_KINDS } from './node-registry';

const PaletteImpl: React.FC = () => {
  const handleDragStart = useCallback((event: React.DragEvent, nodeType: string) => {
    event.dataTransfer.setData('application/reactflow', nodeType);
    event.dataTransfer.effectAllowed = 'move';
  }, []);
  
  return (
    <div className="w-64 bg-white border-r border-gray-200 p-4 overflow-y-auto">
      <div className="mb-4">
        <h3 className="text-sm font-bold text-gray-700 mb-1">Node Palette</h3>
        <p className="text-xs text-gray-500">Drag nodes onto canvas</p>
      </div>
      
      <div className="space-y-2">
        {NODE_KINDS.map((kind) => {
          const Icon = kind.paletteIcon;

          return (
            <div
              key={kind.paletteKey}
              draggable
              onDragStart={(e) => handleDragStart(e, kind.paletteKey)}
              className="flex items-center gap-3 p-3 rounded-lg border-2 cursor-move hover:shadow-md transition-all hover:scale-105"
              style={{
                borderColor: kind.paletteColor,
                backgroundColor: kind.paletteBgColor,
              }}
            >
              <div
                className="flex items-center justify-center rounded-full p-2"
                style={{ backgroundColor: kind.paletteColor }}
              >
                <Icon size={16} className="text-white" />
              </div>

              <div className="flex-1">
                <div className="text-sm font-semibold" style={{ color: kind.paletteColor }}>
                  {kind.paletteLabel}
                </div>
                <div className="text-xs text-gray-600">
                  {kind.paletteDescription}
                </div>
              </div>
            </div>
          );
        })}
      </div>
      
      <div className="mt-6 p-3 bg-blue-50 rounded-lg border border-blue-200">
        <h4 className="text-xs font-bold text-blue-900 mb-2">Quick Guide</h4>
        <ul className="text-xs text-blue-800 space-y-1">
          <li>• Drag nodes onto canvas</li>
          <li>• Double-click to edit labels</li>
          <li>• Connect nodes by dragging handles</li>
          <li>• Delete nodes with trash icon</li>
        </ul>
      </div>
    </div>
  );
};

export const Palette = React.memo(PaletteImpl);

export default Palette;
