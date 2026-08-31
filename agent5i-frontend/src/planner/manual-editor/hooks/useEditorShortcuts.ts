"use client";

import { useEffect } from 'react';

/**
 * Wires Ctrl/Cmd+Z, Ctrl/Cmd+Y, and Ctrl/Cmd+Shift+Z to undo/redo.
 *
 * Skips when the active element is an input/textarea/contentEditable so
 * keystrokes inside node-edit forms don't accidentally rewind history.
 */
export function useEditorShortcuts(
  undo: () => void,
  redo: () => void,
  canUndo: () => boolean,
  canRedo: () => boolean,
): void {
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent): void => {
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.isContentEditable)
      ) {
        return;
      }

      const mod = event.ctrlKey || event.metaKey;
      if (!mod) return;

      if (event.key === 'z' && !event.shiftKey) {
        event.preventDefault();
        if (canUndo()) undo();
        return;
      }

      if (event.key === 'y') {
        event.preventDefault();
        if (canRedo()) redo();
        return;
      }

      if (event.key === 'z' && event.shiftKey) {
        event.preventDefault();
        if (canRedo()) redo();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [undo, redo, canUndo, canRedo]);
}
