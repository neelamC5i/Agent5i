"use client";

import React, { useCallback } from 'react';
import { Trash2 } from 'lucide-react';
import { isSystemReadOnlyNode } from '../utils/nodeIdentity';
import { SYNTHETIC_START_ID } from '../constants';
import {
  BidirectionalHandles,
  EditableNodeProps,
  getOriginStyle,
} from './shared';

export const EditableStartNode: React.FC<EditableNodeProps> = ({ data, id }) => {
  const originStyle = getOriginStyle(data.origin);
  const isSystemNode = id === SYNTHETIC_START_ID || isSystemReadOnlyNode(data);

  const handleDeleteClick = useCallback(() => {
    if (isSystemNode) {
      alert('System-injected Start nodes cannot be deleted.');
      return;
    }
    if (data.onDelete && window.confirm(`Delete node "${data.label}"?`)) {
      data.onDelete();
    }
  }, [data, isSystemNode]);

  return (
    <div className="group" style={{ position: 'relative', display: 'inline-block' }}>
      <div style={{
        width: '140px',
        height: '70px',
        borderRadius: '70px / 35px',
        background: 'linear-gradient(135deg, #dcfce7 0%, #bbf7d0 100%)',
        border: '3px solid #16a34a',
        boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        position: 'relative',
      }}>
        <BidirectionalHandles color="#16a34a" />
        <span style={{ fontWeight: 'bold', fontSize: '14px', color: '#166534', zIndex: 10 }}>
          {data.label || 'START'}
        </span>
      </div>

      <div style={{
        position: 'absolute', top: '-8px', right: '-8px',
        fontSize: '11px', padding: '4px 8px', borderRadius: '12px',
        color: 'white', fontWeight: '600', background: originStyle.badgeBg,
        zIndex: 20, boxShadow: '0 2px 4px rgba(0,0,0,0.2)',
      }}>
        {originStyle.badgeText}
      </div>

      <div className="absolute opacity-0 group-hover:opacity-100 transition-opacity"
        style={{ position: 'absolute', top: '-8px', left: '-8px', zIndex: 30 }}>
        <button onClick={handleDeleteClick}
          className="bg-red-500 text-white p-1.5 rounded-full hover:bg-red-600 transition shadow-md"
          style={{ width: '28px', height: '28px', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <Trash2 size={14} />
        </button>
      </div>
    </div>
  );
};
