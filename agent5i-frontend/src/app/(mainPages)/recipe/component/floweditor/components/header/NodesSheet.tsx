import React from 'react';
import { Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet';
import { Agent } from '../../../../../../../../types/dashboard';
import { ToolList } from '../../../../../../../../types/tools';
import { AgentPattern } from '../../../../../pattern/types';
import NodeCategoryList from '../NodeCategoryList';

interface NodesSheetProps {
  isOpen: boolean;
  setIsOpen: React.Dispatch<React.SetStateAction<boolean>>;
  data: any[];
  toolsList: any[];
  customAgent: any[];
  patterns?: AgentPattern[];
  utilityNodes: any[];
  stickyNoteTemplate: any;
  onAddAgent: (node: Agent) => void;
  onAddTool: (node: ToolList) => void;
  onAddUtilityNode: (node: any) => void;
  onAddStickyNote: (node: any) => void;
  onAddPattern?: (pattern: AgentPattern) => void;
}

const NodesSheet: React.FC<NodesSheetProps> = ({
  isOpen,
  setIsOpen,
  data,
  toolsList,
  customAgent,
  patterns = [],
  utilityNodes,
  stickyNoteTemplate,
  onAddAgent,
  onAddTool,
  onAddUtilityNode,
  onAddStickyNote,
  onAddPattern
}) => {
  return (
    <Sheet open={isOpen} onOpenChange={setIsOpen}>
      <SheetTrigger asChild>
        <Button
          size="sm"
          variant="outline"
          className="flex items-center gap-1 rounded"
          title='Add Agent/Tool'
        >
          <Plus className="h-4 w-4" />
          <span className="hidden sm:inline">Add</span>
        </Button>
      </SheetTrigger>
      <SheetContent side="right" className="top-5rem px-2 py-4 bg-popover">
        <SheetHeader>
          <SheetTitle className="text-popover-foreground">Tools and Agents</SheetTitle>
          <SheetDescription className=''>
            <NodeCategoryList
              data={data}
              toolsList={toolsList}
              customAgent={customAgent}
              patterns={patterns}
              utilityNodes={utilityNodes}
              stickyNoteTemplate={stickyNoteTemplate}
              onAddAgent={onAddAgent}
              onAddTool={onAddTool}
              onAddUtilityNode={onAddUtilityNode}
              onAddStickyNote={onAddStickyNote}
              onAddPattern={onAddPattern}
            />

            {/* <div className="flex justify-end">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setIsOpen(false)}
                className="text-popover-foreground"
              >
                Done
              </Button>
            </div> */}
          </SheetDescription>
        </SheetHeader>
      </SheetContent>
    </Sheet>
  );
};

export default NodesSheet;