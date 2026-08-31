'use client';

import React from 'react';
import { Controls } from '@xyflow/react';
import { Button } from '@/components/ui/button';
import { Eye, EyeOff, Grid } from 'lucide-react';

interface TemplateControlsProps {
  showMinimap: boolean;
  setShowMinimap: React.Dispatch<React.SetStateAction<boolean>>;
  showGrid: boolean;
  setShowGrid: React.Dispatch<React.SetStateAction<boolean>>;
}

const TemplateControls = ({ 
  showMinimap, 
  setShowMinimap, 
  showGrid, 
  setShowGrid 
}: TemplateControlsProps) => {
  return (
    <div className="template-controls-container">
      {/* Standard ReactFlow Controls */}
      <Controls />
      
      {/* Custom Controls Panel */}
      <div className="flex flex-col gap-1 absolute right-3 top-16 bg-background border border-border rounded-md p-1 shadow-md z-[1000]">
        {/* View Controls */}
        <div className="flex flex-col gap-1 border-b border-border pb-1 mb-1">
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={() => setShowMinimap(!showMinimap)}
            className="h-8 w-8"
            title={`${showMinimap ? 'Hide' : 'Show'} Minimap`}
          >
            {showMinimap ? <EyeOff size={16} /> : <Eye size={16} />}
          </Button>
          
          <Button 
            variant="ghost" 
            size="icon" 
            onClick={() => setShowGrid(!showGrid)}
            className="h-8 w-8"
            title={`${showGrid ? 'Hide' : 'Show'} Grid`}
          >
            <Grid size={16} />
          </Button>
        </div>
        
      </div>
    </div>
  );
};

export default TemplateControls;