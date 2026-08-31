"use client";
import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import AgenBuilderIcon from "@/components/icons/agentBuilderIcon";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Dialog, DialogContent, DialogFooter, DialogTitle } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { getAgentComments } from "@/app/services/agentbuilder";
import { ArrowRightIcon } from "lucide-react";

interface AgentDetailDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  selectedAgent: any;
  handleEdit: (agent: any) => void;
  // onRaiseRequest: () => void;
  formatDate: (dateString: string) => string;
}

export default function AgentDetailDialog({
  isOpen,
  onOpenChange,
  selectedAgent,
  handleEdit,
  // onRaiseRequest,
  formatDate
}: AgentDetailDialogProps) {
  const [comments, setComments] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    // Fetch comments when dialog opens and agent is selected
    if (isOpen && selectedAgent) {
      // Get the agent ID from either structure
      const agentId = selectedAgent.id || selectedAgent.agentDetails?.id;

      if (agentId) {
        setLoading(true);
        getAgentComments(agentId)
          .then((data) => {
            setComments(data);
          })
          .catch((error) => {
            console.error("Error fetching agent comments:", error);
          })
          .finally(() => {
            setLoading(false);
          });
      }
    }
  }, [isOpen, selectedAgent]);

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "approved":
        return <Badge className="bg-green-500 hover:bg-green-600 p-1 rounded-lg">Approved</Badge>;
      case "rejected":
        return <Badge className="bg-red-500 hover:bg-red-600 p-1 rounded-lg">Rejected</Badge>;
      case "pending":
        return <Badge className="bg-amber-500 hover:bg-amber-600 p-1 rounded-lg">Under Review</Badge>;
      default:
        return <Badge>{status}</Badge>;
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[700px] p-0 overflow-hidden">
        {/* Header with agent name and close button */}
        <div className="bg-primary/10 p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="bg-primary/20 p-2 rounded-full overflow-hidden">
                {selectedAgent?.image_url ? (
                  <img src={selectedAgent.image_url} alt={selectedAgent.name} className="w-8 h-8 rounded-full object-cover" />
                ) : (
                  <AgenBuilderIcon className="w-8 h-8" />
                )}
              </div>
              <div>
                <DialogTitle className="text-xl font-bold">{selectedAgent?.name}</DialogTitle>
                <p className="text-sm text-muted-foreground">
                  Created on {selectedAgent && formatDate(selectedAgent.created_on)}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Status History with timeline design */}
        <ScrollArea className="h-[400px] p-4 space-y-4">
          {loading ? (
            <div className="flex justify-center items-center h-full">
              <p>Loading comments...</p>
            </div>
          ) : (
            <>
              {comments && comments.length > 0 ? (
                <div>
                  <h3 className="text-lg font-semibold mb-2">Review History</h3>
                  <div className="relative ml-4 pl-6 border-l-2 border-primary/30 space-y-6 py-2">
                    {comments.map((comment: any, index: number) => (
                      <div key={index} className="relative">
                        {/* Timeline dot */}
                        <div className="absolute w-3 h-3 rounded-full bg-primary left-[-30px] top-[50%]"></div>
                        {/* Status card */}
                        <div className="bg-card p-4 rounded-lg shadow-sm">
                          <div className="flex justify-between items-center mb-2">
                            <div className="font-medium">
                              {getStatusBadge(comment.status_from)}
                              <ArrowRightIcon className="inline-block mx-2" />
                              {getStatusBadge(comment.status_to)}
                            </div>
                            <div className="text-xs text-muted-foreground">{formatDate(comment.status_changed_on)}</div>
                          </div>
                          <p className="text-sm">{comment.comments}</p>
                          <div className="flex justify-between items-center mt-2 text-xs text-muted-foreground">
                            <div>
                              <span className="font-medium">Changed by:</span>{" "}
                              {comment.status_changed_by_username || "Unknown"}
                            </div>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="text-center text-muted-foreground p-4">No comments available for this agent.</div>
              )}
            </>
          )}
        </ScrollArea>

        {/* Footer with action buttons */}
        <DialogFooter className="px-6 py-4 bg-muted/30 border-t">
          {selectedAgent?.status === "rejected" && (
            <Button className="bg-primary hover:bg-primary/90" onClick={() => handleEdit(selectedAgent)}>
              Edit Agent
            </Button>
          )}
          {/* {selectedAgent?.status === "rejected" && (
            <Button variant="secondary" onClick={onRaiseRequest}>
              Raise Request
            </Button>
          )} */}
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Close
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
