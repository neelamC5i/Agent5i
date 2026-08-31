import React, { useState, useEffect } from 'react';
import { 
  MousePointer2, 
  Keyboard, 
  Wrench, 
  ChevronRight 
} from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle
} from '@/components/ui/dialog';

interface HelpDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const HelpDialog: React.FC<HelpDialogProps> = ({ open, onOpenChange }) => {
  const [activeTab, setActiveTab] = useState<'basics' | 'shortcuts' | 'nodes'>('basics');
  
  // Add a cleanup effect when the dialog closes
  useEffect(() => {
    if (!open) {
      // Return focus to the document body when the dialog closes
      document.body.focus();
      
      // Make sure all scroll locks are released
      document.body.style.overflow = '';
      document.body.style.pointerEvents = '';
      
      // Small delay to ensure flow editor regains focus
      setTimeout(() => {
        // Find and focus the flow editor container to restore its event handling
        const flowContainer = document.querySelector('.react-flow');
        if (flowContainer) {
          (flowContainer as HTMLElement).focus();
        }
      }, 100);
    }
  }, [open]);

  return (
    <Dialog 
      open={open} 
      onOpenChange={(newOpen) => {
        // When closing, ensure we clean up properly
        if (!newOpen) {
          // Return focus to body before closing
          document.body.focus();
        }
        onOpenChange(newOpen);
      }}
    >
      <DialogContent 
        className="max-w-4xl max-h-[80vh] overflow-y-auto"
        // Make sure clicking dialog content doesn't block flow events
        onPointerDownOutside={(e) => {
          e.preventDefault();
        }}
        // Ensure keyboard events don't get trapped
        onEscapeKeyDown={() => {
          onOpenChange(false);
        }}
        // Add this to prevent event capturing that might interfere with flow
        onInteractOutside={(e) => {
          e.preventDefault();
        }}
      >
        <DialogHeader>
          <DialogTitle>Orchestrator Editor Help</DialogTitle>
          <DialogDescription>
            Learn how to use the Orchestrator editor effectively
          </DialogDescription>
        </DialogHeader>
        
        <div className="flex mt-4">
          {/* Sidebar Navigation */}
          <div className="w-48 border-r pr-4">
            <div 
              className={`flex items-center p-2 mb-2 rounded-md cursor-pointer ${
                activeTab === 'basics' ? 'bg-accent text-accent-foreground' : 'hover:bg-accent/50'
              }`}
              onClick={() => setActiveTab('basics')}
            >
              <MousePointer2 className="mr-2 h-4 w-4" />
              <span>Basics</span>
              {activeTab === 'basics' && <ChevronRight className="ml-auto h-4 w-4" />}
            </div>
            
            <div 
              className={`flex items-center p-2 mb-2 rounded-md cursor-pointer ${
                activeTab === 'shortcuts' ? 'bg-accent text-accent-foreground' : 'hover:bg-accent/50'
              }`}
              onClick={() => setActiveTab('shortcuts')}
            >
              <Keyboard className="mr-2 h-4 w-4" />
              <span>Shortcuts</span>
              {activeTab === 'shortcuts' && <ChevronRight className="ml-auto h-4 w-4" />}
            </div>
            
            <div 
              className={`flex items-center p-2 mb-2 rounded-md cursor-pointer ${
                activeTab === 'nodes' ? 'bg-accent text-accent-foreground' : 'hover:bg-accent/50'
              }`}
              onClick={() => setActiveTab('nodes')}
            >
              <Wrench className="mr-2 h-4 w-4" />
              <span>Nodes</span>
              {activeTab === 'nodes' && <ChevronRight className="ml-auto h-4 w-4" />}
            </div>
          </div>
          
          {/* Content Area */}
          <div className="flex-1 pl-6">
            {activeTab === 'basics' && <BasicsContent />}
            {activeTab === 'shortcuts' && <ShortcutsContent />}
            {activeTab === 'nodes' && <NodesContent />}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};

const BasicsContent = () => (
  <div>
    <h3 className="text-lg font-semibold mb-2">Getting Started</h3>
    <p className="mb-4">
      The Orchestrator editor allows you to visually design and connect AI agent workflows.
    </p>
    
    <h4 className="font-medium mb-2">Basic Navigation:</h4>
    <ul className="list-disc pl-6 mb-4 space-y-2">
      <li><strong>Pan:</strong> Click and drag on the empty canvas to move around</li>
      <li><strong>Zoom:</strong> Use mouse wheel or pinch gestures to zoom in/out</li>
      <li><strong>Select:</strong> Click on a node to select it</li>
      <li><strong>Multi-select:</strong> Hold Shift while clicking or drag a selection box</li>
    </ul>
    
    <h4 className="font-medium mb-2">Creating Nodes:</h4>
    <ul className="list-disc pl-6 mb-4 space-y-2">
      <li>Click the <strong>Add</strong> button to open the node browser</li>
      <li>Select an agent or tool to add to your flow</li>
      <li>Click the <strong>Note</strong> button to add a sticky note</li>
    </ul>
    
    <h4 className="font-medium mb-2">Connecting Nodes:</h4>
    <ul className="list-disc pl-6 mb-4 space-y-2">
      <li>Drag from a node&apos;s output handle to another node&apos;s input handle</li>
      <li>Click on a connection to select it</li>
      <li>Press Delete to remove a selected connection</li>
    </ul>
  </div>
);

const ShortcutsContent = () => (
  <div>
    <h3 className="text-lg font-semibold mb-2">Keyboard Shortcuts</h3>
    <p className="mb-4">
      These keyboard shortcuts will help you work more efficiently.
    </p>
    
    <div className="grid grid-cols-2 gap-x-4 gap-y-2">
      <div className="font-medium">Ctrl + A</div>
      <div>Select all nodes</div>
      
      <div className="font-medium">Delete / Backspace</div>
      <div>Delete selected elements</div>
      
      <div className="font-medium">Ctrl + C</div>
      <div>Copy selected nodes</div>
      
      <div className="font-medium">Ctrl + V</div>
      <div>Paste copied nodes</div>
      
      <div className="font-medium">Ctrl + X</div>
      <div>Cut selected nodes</div>
      
      <div className="font-medium">Ctrl + Z</div>
      <div>Undo last action</div>
      
      <div className="font-medium">Ctrl + Y / Ctrl + Shift + Z</div>
      <div>Redo last action</div>
      
      <div className="font-medium">Ctrl + S</div>
      <div>Save flow</div>
      
      <div className="font-medium">Shift + Drag</div>
      <div>Multi-select nodes</div>
    </div>
  </div>
);

const NodesContent = () => (
  <div>
    <h3 className="text-lg font-semibold mb-2">Node Types</h3>
    <p className="mb-4">
      Orchestrator supports various node types that serve different purposes.
    </p>
    
    <h4 className="font-medium mb-2">Agent Nodes:</h4>
    <p className="mb-4">
      Agent nodes represent AI agents that can process information, make decisions, or take actions.
      Configure agents by clicking on them to open their settings panel.
    </p>
    
    <h4 className="font-medium mb-2">Tool Nodes:</h4>
    <p className="mb-4">
      Tool nodes provide specific functionalities like data retrieval, calculations, or API calls.
      Connect tools to agents to extend their capabilities.
    </p>
    
    <h4 className="font-medium mb-2">Control Flow Nodes:</h4>
    <p className="mb-4">
      Control flow nodes like loops and conditionals allow you to create complex logic in your flows.
    </p>
    
    <h4 className="font-medium mb-2">Sticky Notes:</h4>
    <p className="mb-4">
      Add comments or documentation to your flow with sticky notes. These won&apos;t affect the execution
      but help document your workflow.
    </p>
  </div>
);

export default HelpDialog;