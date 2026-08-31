import React, { useEffect, useState } from 'react';
import DeleteConfirmationDialog from './DeleteConfirmationDialog';

interface KeyboardShortcutsProps {
  onDelete: (ids: string[]) => void;
  onDeleteEdges: (ids: string[]) => void; // Add this new prop
  onCopy: () => void;
  onPaste: () => void;
  onCut: () => void;
  onUndo: () => void;
  onRedo: () => void;
  onSelectAll: () => void;
  canUndo: boolean;
  canRedo: boolean;
  selectedNodeIds: string[];
  selectedEdgeIds: string[]; // Add this new prop
  onSave?: () => void;
}

const KeyboardShortcuts: React.FC<KeyboardShortcutsProps> = ({
  onDelete,
  onDeleteEdges, // Add this new prop
  onCopy,
  onPaste,
  onCut,
  onUndo,
  onRedo,
  onSelectAll,
  canUndo,
  canRedo,
  selectedNodeIds,
  selectedEdgeIds, // Add this new prop
  onSave,
}) => {
  const [showDeleteDialog, setShowDeleteDialog] = useState(false);
  const [pendingDeleteNodeIds, setPendingDeleteNodeIds] = useState<string[]>([]);
  const [pendingDeleteEdgeIds, setPendingDeleteEdgeIds] = useState<string[]>([]);
  const [deleteElementType, setDeleteElementType] = useState<'node' | 'edge' | 'mixed'>('node');
  
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      // Check if the target is an input or textarea element
      const target = event.target as HTMLElement;
      if (
        target.tagName === 'INPUT' ||
        target.tagName === 'TEXTAREA' ||
        target.isContentEditable
      ) {
        return; // Don't capture keyboard shortcuts when typing in form elements
      }
      
      // Delete: Delete or Backspace
      if ((event.key === 'Delete' || event.key === 'Backspace')) {
        // Check if we have selected nodes or edges
        const hasSelectedNodes = selectedNodeIds.length > 0;
        const hasSelectedEdges = selectedEdgeIds.length > 0;
        
        if (hasSelectedNodes || hasSelectedEdges) {
          event.preventDefault(); // Prevent ReactFlow's default deletion
          event.stopPropagation();
          
          // Determine what type of elements we're deleting
          if (hasSelectedNodes && hasSelectedEdges) {
            setDeleteElementType('mixed');
          } else if (hasSelectedNodes) {
            setDeleteElementType('node');
          } else {
            setDeleteElementType('edge');
          }
          
          // Store the IDs to delete
          if (hasSelectedNodes) {
            setPendingDeleteNodeIds([...selectedNodeIds]);
          }
          
          if (hasSelectedEdges) {
            setPendingDeleteEdgeIds([...selectedEdgeIds]);
          }
          
          setShowDeleteDialog(true);
          return;
        }
      }

      // Copy: Ctrl+C
      if ((event.ctrlKey || event.metaKey) && event.key === 'c') {
        event.preventDefault();
        onCopy();
      }

      // Paste: Ctrl+V
      if ((event.ctrlKey || event.metaKey) && event.key === 'v') {
        event.preventDefault();
        onPaste();
      }

      // Cut: Ctrl+X
      if ((event.ctrlKey || event.metaKey) && event.key === 'x') {
        event.preventDefault();
        onCut();
      }

      // Undo: Ctrl+Z
      if ((event.ctrlKey || event.metaKey) && event.key === 'z' && !event.shiftKey) {
        event.preventDefault();
        if (canUndo) onUndo();
      }

      // Redo: Ctrl+Y or Ctrl+Shift+Z
      if (
        ((event.ctrlKey || event.metaKey) && event.key === 'y') ||
        ((event.ctrlKey || event.metaKey) && event.shiftKey && event.key === 'z')
      ) {
        event.preventDefault();
        if (canRedo) onRedo();
      }

      // Select All: Ctrl+A
      if ((event.ctrlKey || event.metaKey) && event.key === 'a') {
        event.preventDefault();
        onSelectAll();
      }

      // Save: Ctrl+S
      if ((event.ctrlKey || event.metaKey) && event.key === 's') {
        event.preventDefault();
        if (onSave) {
          console.log("Saving with keyboard shortcut");
          onSave();
        }
      }
    };

    // Add event listener for key down events at the top level
    // Use capture phase to intercept events before ReactFlow handles them
    window.addEventListener('keydown', handleKeyDown, true);

    // Clean up
    return () => {
      window.removeEventListener('keydown', handleKeyDown, true);
    };
  }, [
    onDelete,
    onDeleteEdges,
    onCopy,
    onPaste,
    onCut,
    onUndo,
    onRedo,
    onSelectAll,
    canUndo,
    canRedo,
    selectedNodeIds,
    selectedEdgeIds,
    onSave,
  ]);

  // Handle confirmed deletion
  const handleConfirmDelete = () => {
    if (pendingDeleteNodeIds.length > 0) {
      onDelete(pendingDeleteNodeIds);
      setPendingDeleteNodeIds([]);
    }
    
    if (pendingDeleteEdgeIds.length > 0) {
      onDeleteEdges(pendingDeleteEdgeIds);
      setPendingDeleteEdgeIds([]);
    }
  };

  // Calculate total count of selected elements for the dialog
  const totalSelectedCount = pendingDeleteNodeIds.length + pendingDeleteEdgeIds.length;

  // Render the confirmation dialog
  return (
    <>
      <DeleteConfirmationDialog
        open={showDeleteDialog}
        onOpenChange={setShowDeleteDialog}
        onConfirm={handleConfirmDelete}
        elementType={deleteElementType}
        selectedCount={totalSelectedCount}
      />
    </>
  );
};

export default KeyboardShortcuts;
