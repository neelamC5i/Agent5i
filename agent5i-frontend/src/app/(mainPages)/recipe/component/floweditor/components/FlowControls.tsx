import React from 'react';
import {  
  Copy, 
  Clipboard, 
  Scissors, 
  CornerUpLeft, 
  CornerUpRight,
  MousePointer,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Controls } from '@xyflow/react';

interface FlowControlsProps {
  // onDelete: (ids: string[]) => void;
  onCopy: () => void;
  onPaste: () => void;
  onCut: () => void;
  onUndo: () => void;
  onRedo: () => void;
  onSelectAll: () => void;
  canUndo: boolean;
  canRedo: boolean;
  selectedNodeIds: string[];
}

const FlowControls: React.FC<FlowControlsProps> = ({
  onCopy,
  onPaste,
  onCut,
  onUndo,
  onRedo,
  onSelectAll,
  canUndo,
  canRedo,
  selectedNodeIds,
}) => {
  const hasSelectedNodes = selectedNodeIds.length > 0;
  
  return (
    <div className="flow-controls-container">
      {/* Standard ReactFlow Controls */}
      <Controls />
      
      {/* Custom Controls Panel - Add higher z-index */}
      <div className="flex flex-col gap-1 absolute right-3 top-16 bg-background border border-border rounded-md p-1 shadow-md z-[1000]">
        {/* Edit Controls */}
        <div className="flex flex-col gap-1 border-b border-border pb-1 mb-1">
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={onSelectAll}
            className="h-8 w-8"
            title="Select All (Ctrl+A)"
          >
            <MousePointer size={16} />
          </Button>
        </div>
        
        {/* Clipboard Controls */}
        <div className="flex flex-col gap-1 border-b border-border pb-1 mb-1">
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={onCopy}
            disabled={!hasSelectedNodes}
            className={`h-8 w-8 ${!hasSelectedNodes ? 'opacity-50' : ''}`}
            title="Copy (Ctrl+C)"
          >
            <Copy size={16} />
          </Button>
          
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={onPaste}
            className="h-8 w-8"
            title="Paste (Ctrl+V)"
          >
            <Clipboard size={16} />
          </Button>
          
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={onCut}
            disabled={!hasSelectedNodes}
            className={`h-8 w-8 ${!hasSelectedNodes ? 'opacity-50' : ''}`}
            title="Cut (Ctrl+X)"
          >
            <Scissors size={16} />
          </Button>
        </div>
        
        {/* History Controls */}
        <div className="flex flex-col gap-1 border-b border-border pb-1">
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={onUndo}
            disabled={!canUndo}
            className={`h-8 w-8 ${!canUndo ? 'opacity-50' : ''}`}
            title="Undo (Ctrl+Z)"
          >
            <CornerUpLeft size={16} />
          </Button>
          
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={onRedo}
            disabled={!canRedo}
            className={`h-8 w-8 ${!canRedo ? 'opacity-50' : ''}`}
            title="Redo (Ctrl+Y)"
          >
            <CornerUpRight size={16} />
          </Button>
        </div>
        
      </div>
    </div>
  );
};

export default FlowControls;