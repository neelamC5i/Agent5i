"use client";

import { useCallback, useEffect, useRef, useState } from 'react';

export const CUSTOM_LANE_SENTINEL = '__custom__';

export interface NodeEditCommit {
  label: string;
  description?: string;
  swimlane?: string;
}

export interface UseNodeEditFormStateArgs {
  initialLabel: string;
  /** Optional - Decision nodes don't carry a description. */
  initialDescription?: string;
  initialSwimlane?: string;
  onEditingStart?: () => void;
  onEditingEnd?: () => void;
  onCommit: (vals: NodeEditCommit) => void;
}

export interface UseNodeEditFormStateReturn {
  isEditing: boolean;
  beginEdit: () => void;
  commit: () => void;
  cancel: () => void;
  editLabel: string;
  setEditLabel: (v: string) => void;
  editDescription: string;
  setEditDescription: (v: string) => void;
  editSwimlaneSelect: string;
  setEditSwimlaneSelect: (v: string) => void;
  editSwimlaneCustom: string;
  setEditSwimlaneCustom: (v: string) => void;
  customError: boolean;
  clearCustomError: () => void;
}

/**
 * Shared form state for the inline node editor: controlled label /
 * description / swimlane fields, reset-on-data-change while idle, the
 * "+ New department" empty-input trap, and the editing-start/end notifier.
 *
 * The notifier effect depends ONLY on `isEditing`; callbacks are pulled
 * via refs so a fresh callback identity never retriggers it. Earlier code
 * depended on `[isEditing, data]` and left the canvas stuck in a "still
 * editing" state long after the form had closed.
 */
export function useNodeEditFormState({
  initialLabel,
  initialDescription,
  initialSwimlane,
  onEditingStart,
  onEditingEnd,
  onCommit,
}: UseNodeEditFormStateArgs): UseNodeEditFormStateReturn {
  const [isEditing, setIsEditing] = useState(false);
  const [editLabel, setEditLabel] = useState(initialLabel);
  const [editDescription, setEditDescription] = useState(initialDescription ?? '');
  const [editSwimlaneSelect, setEditSwimlaneSelect] = useState(initialSwimlane ?? '');
  const [editSwimlaneCustom, setEditSwimlaneCustom] = useState('');
  const [customError, setCustomError] = useState(false);

  // Reset form fields when the underlying node data changes while the form
  // is closed - mid-edit changes from the outside must NOT clobber input.
  useEffect(() => {
    if (!isEditing) {
      setEditLabel(initialLabel);
      setEditDescription(initialDescription ?? '');
      setEditSwimlaneSelect(initialSwimlane ?? '');
      setEditSwimlaneCustom('');
      setCustomError(false);
    }
  }, [initialLabel, initialDescription, initialSwimlane, isEditing]);

  // Refs hold the latest callback identities so the notifier effect can
  // depend on `[isEditing]` alone. Refs are written every render so the
  // next toggle always sees the freshest function.
  const onStartRef = useRef(onEditingStart);
  const onEndRef = useRef(onEditingEnd);
  onStartRef.current = onEditingStart;
  onEndRef.current = onEditingEnd;
  useEffect(() => {
    if (isEditing) onStartRef.current?.();
    else onEndRef.current?.();
  }, [isEditing]);

  const onCommitRef = useRef(onCommit);
  onCommitRef.current = onCommit;

  const beginEdit = useCallback(() => setIsEditing(true), []);

  const commit = useCallback(() => {
    if (
      editSwimlaneSelect === CUSTOM_LANE_SENTINEL &&
      editSwimlaneCustom.trim() === ''
    ) {
      setCustomError(true);
      return;
    }
    if (editLabel.trim()) {
      const resolvedSwimlane =
        editSwimlaneSelect === CUSTOM_LANE_SENTINEL
          ? editSwimlaneCustom.trim()
          : editSwimlaneSelect;
      onCommitRef.current({
        label: editLabel.trim(),
        description: editDescription.trim() || undefined,
        swimlane: resolvedSwimlane || undefined,
      });
    }
    setIsEditing(false);
  }, [editLabel, editDescription, editSwimlaneSelect, editSwimlaneCustom]);

  const cancel = useCallback(() => {
    setEditLabel(initialLabel);
    setEditDescription(initialDescription ?? '');
    setEditSwimlaneSelect(initialSwimlane ?? '');
    setEditSwimlaneCustom('');
    setCustomError(false);
    setIsEditing(false);
  }, [initialLabel, initialDescription, initialSwimlane]);

  const clearCustomError = useCallback(() => setCustomError(false), []);

  return {
    isEditing,
    beginEdit,
    commit,
    cancel,
    editLabel,
    setEditLabel,
    editDescription,
    setEditDescription,
    editSwimlaneSelect,
    setEditSwimlaneSelect,
    editSwimlaneCustom,
    setEditSwimlaneCustom,
    customError,
    clearCustomError,
  };
}
