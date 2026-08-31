import React, { useState, useEffect } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { publishAgent } from "@/app/services/agentbuilder";

import OverviewTab from "./OverviewTab";
import ParametersTab from "./ParametersTab";
import SystemPromptTab from "./SystemPromptTab";
import CommentsTab from "./CommentsTab";
import CommentDialog from "./CommentDialog";
import { useToast } from "@/hooks/use-toast";

interface AgentDetailDialogNewProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  selectedAgent: any;
  formatDate: (date: string) => string;
  onActionComplete?: () => void;
}

const AgentDetailDialogNew = ({
  isOpen,
  onOpenChange,
  selectedAgent,
  formatDate,
  onActionComplete
}: AgentDetailDialogNewProps) => {
  const [actionType, setActionType] = useState<"approve" | "reject" | null>(null);
  const [isCommentDialogOpen, setIsCommentDialogOpen] = useState(false);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const [isActionInProgress, setIsActionInProgress] = useState(false);
  const { toast } = useToast();

  // Reset refreshTrigger when dialog is opened with a new agent
  useEffect(() => {
    if (isOpen && selectedAgent && !isActionInProgress) {
      setRefreshTrigger(0);
    }
  }, [isOpen, selectedAgent?.id, isActionInProgress]);

  // Reset action states when dialog is closed
  useEffect(() => {
    if (!isOpen) {
      setActionType(null);
      setIsCommentDialogOpen(false);
      setIsActionInProgress(false);
    }
  }, [isOpen]);

  if (!selectedAgent) {
    return null;
  }

  const handleAction = (type: "approve" | "reject") => {
    setActionType(type);
    setIsCommentDialogOpen(true);
  };

  const submitAction = async (comment: string) => {
    if (!actionType) return;

    setIsActionInProgress(true);
    
    try {
      console.log(`${actionType} agent:`, selectedAgent.id, "with comment:", comment);
      // Call the API to update the agent status
      const payload = {
        status_from: selectedAgent?.status || "pending",
        status_to: actionType === "approve" ? "approved" : "rejected",
        comments: comment
      };

      const response = await publishAgent(selectedAgent?.id, payload);
      if (response.ok) {
        toast({
          title: "Action Completed",
          description: `Agent has been ${actionType === "approve" ? "approved" : "rejected"} successfully.`,
          variant: "success",
          duration: 2000
        });
        
        // Close the dialog immediately after successful action
        setActionType(null);
        setIsCommentDialogOpen(false);
        onOpenChange(false);
        
        // Refresh agent list after a short delay to ensure dialog is closed
        setTimeout(() => {
          if (onActionComplete) {
            onActionComplete();
          }
        }, 300);
        
      } else {
        toast({
          title: "Submission Failed",
          description: "There was an error submitting your action.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      console.error(`Error ${actionType}ing agent:`, error);
      toast({
        title: "Submission Failed",
        description: "An unexpected error occurred while processing your action.",
        variant: "destructive",
        duration: 2000
      });
    } finally {
      setIsActionInProgress(false);
    }
  };

  return (
    <>
      <Dialog open={isOpen} onOpenChange={onOpenChange}>
        <DialogContent className="sm:max-w-[800px] max-h-[90vh] overflow-hidden flex flex-col p-0">
          {/* Header */}
          <div className="p-4 border-b bg-gradient-to-tr from-primary/5 to-transparent backdrop-blur-sm">
            <DialogHeader>
              <div className="flex items-center gap-3">
                <div className="bg-gradient-to-br from-primary/20 to-primary/10 p-2.5 rounded-full shadow-sm">
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="20"
                    height="20"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="text-primary"
                  >
                    <path d="M12 2a5 5 0 0 0-5 5v2a5 5 0 0 0 10 0V7a5 5 0 0 0-5-5Z"></path>
                    <path d="M19 11a2 2 0 0 1 2 2v2a2 2 0 0 1-2 2h-1"></path>
                    <path d="M5 11a2 2 0 0 0-2 2v2a2 2 0 0 0 2 2h1"></path>
                    <path d="M12 19h.01"></path>
                  </svg>
                </div>
                <div className="flex-1">
                  <DialogTitle className="text-lg font-bold tracking-tight">{selectedAgent.name}</DialogTitle>
                  <div className="flex items-center flex-wrap gap-2 mt-1">
                    <div className="bg-muted/50 text-xs font-medium px-2 py-0.5 rounded flex items-center gap-1">
                      <svg
                        xmlns="http://www.w3.org/2000/svg"
                        width="10"
                        height="10"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <circle cx="12" cy="12" r="10" />
                        <polyline points="12 6 12 12 16 14" />
                      </svg>
                      <span>{formatDate(selectedAgent.created_on)}</span>
                    </div>
                    <div className="bg-muted/50 text-xs font-medium px-2 py-0.5 rounded flex items-center gap-1">
                      <svg
                        xmlns="http://www.w3.org/2000/svg"
                        width="10"
                        height="10"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z" />
                      </svg>
                      <span>Agent #{selectedAgent.id}</span>
                    </div>
                  </div>
                </div>{" "}
              </div>
            </DialogHeader>
          </div>
          {/* Tab Navigation */}
          <Tabs defaultValue="overview" className="flex-1 flex flex-col overflow-hidden">
            <div className="flex items-center justify-center border-b">
              <TabsList className="bg-transparent h-10 mb-0 relative p-0 border-0">
                <TabsTrigger
                  value="overview"
                  className="data-[state=active]:shadow-none data-[state=active]:bg-transparent data-[state=active]:border-b-2 data-[state=active]:border-primary rounded-none px-6 h-10"
                >
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="mr-1.5"
                  >
                    <path d="M3 9h18v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9Z" />
                    <path d="m3 9 2.45-4.9A2 2 0 0 1 7.24 3h9.52a2 2 0 0 1 1.8 1.1L21 9" />
                    <path d="M12 3v6" />
                  </svg>
                  Overview
                </TabsTrigger>
                <TabsTrigger
                  value="parameters"
                  className="data-[state=active]:shadow-none data-[state=active]:bg-transparent data-[state=active]:border-b-2 data-[state=active]:border-primary rounded-none px-6 h-10"
                >
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="mr-1.5"
                  >
                    <rect x="3" y="3" width="18" height="18" rx="2" />
                    <path d="M8 12h8" />
                    <path d="M12 8v8" />
                  </svg>
                  Parameters
                </TabsTrigger>{" "}
                <TabsTrigger
                  value="system-prompt"
                  className="data-[state=active]:shadow-none data-[state=active]:bg-transparent data-[state=active]:border-b-2 data-[state=active]:border-primary rounded-none px-6 h-10"
                >
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="mr-1.5"
                  >
                    <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                  </svg>
                  System Prompt
                </TabsTrigger>
                <TabsTrigger
                  value="comments"
                  className="data-[state=active]:shadow-none data-[state=active]:bg-transparent data-[state=active]:border-b-2 data-[state=active]:border-primary rounded-none px-6 h-10"
                >
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="mr-1.5"
                  >
                    <path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z" />
                  </svg>
                  Comments
                </TabsTrigger>
              </TabsList>
            </div>

            {/* Shared ScrollArea for all tabs */}
            <ScrollArea className="flex-1 overflow-auto">
              <div className="p-6">
                {" "}
                {/* Overview Tab */}
                <TabsContent value="overview" className="mt-0 p-0">
                  <OverviewTab selectedAgent={selectedAgent} formatDate={formatDate} refreshTrigger={refreshTrigger} />
                </TabsContent>
                {/* Parameters Tab */}
                <TabsContent value="parameters" className="mt-0 p-0">
                  <ParametersTab selectedAgent={selectedAgent} refreshTrigger={refreshTrigger} />
                </TabsContent>{" "}
                {/* System Prompt Tab */}
                <TabsContent value="system-prompt" className="mt-0 p-0">
                  <SystemPromptTab selectedAgent={selectedAgent} refreshTrigger={refreshTrigger} />
                </TabsContent>{" "}
                {/* Comments Tab */}
                <TabsContent value="comments" className="mt-0 p-0">
                  <CommentsTab selectedAgent={selectedAgent} formatDate={formatDate} refreshTrigger={refreshTrigger} />
                </TabsContent>
                {/* No confirmation UI here anymore - moved to separate dialog */}
              </div>
            </ScrollArea>
          </Tabs>{" "}
          {/* Dialog Footer */}
          <div className="py-3 px-4 border-t bg-gradient-to-r from-muted/50 to-transparent">
            <DialogFooter className="gap-2 sm:gap-2">
              {selectedAgent.status === "pending" ? (
                <>
                  <Button
                    variant="outline"
                    onClick={() => onOpenChange(false)}
                    className="border-gray-200 dark:border-gray-700 hover:bg-muted/30"
                  >
                    Close
                  </Button>
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      onClick={() => handleAction("reject")}
                      className="border-red-200 bg-red-50 text-red-600 hover:bg-red-100 hover:text-red-700 dark:border-red-900/30 dark:bg-red-900/20 dark:text-red-400 dark:hover:bg-red-900/30 px-3"
                    >
                      <svg
                        xmlns="http://www.w3.org/2000/svg"
                        width="14"
                        height="14"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        className="mr-1"
                      >
                        <path d="M18 6 6 18"></path>
                        <path d="m6 6 12 12"></path>
                      </svg>
                      Reject
                    </Button>
                    <Button
                      onClick={() => handleAction("approve")}
                      className="bg-green-600 hover:bg-green-700 dark:bg-green-700 dark:hover:bg-green-800 px-3"
                    >
                      <svg
                        xmlns="http://www.w3.org/2000/svg"
                        width="14"
                        height="14"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        className="mr-1"
                      >
                        <path d="M20 6 9 17l-5-5"></path>
                      </svg>
                      Approve
                    </Button>
                  </div>
                </>
              ) : (
                <Button onClick={() => onOpenChange(false)} className="px-4">
                  Close
                </Button>
              )}
            </DialogFooter>
          </div>
        </DialogContent>
      </Dialog>
      {/* Comment Dialog for approval/rejection */}
      {actionType && (
        <CommentDialog
          isOpen={isCommentDialogOpen}
          onOpenChange={setIsCommentDialogOpen}
          actionType={actionType}
          onSubmit={submitAction}
        />
      )}{" "}
    </>
  );
};

export default AgentDetailDialogNew;
