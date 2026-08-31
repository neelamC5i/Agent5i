import React, { useEffect, useState } from "react";

import { getAgentComments } from "@/app/services/agentbuilder";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import { ArrowRightIcon } from "lucide-react";

interface CommentsTabProps {
  selectedAgent: any;
  formatDate: (date: string) => string;
  refreshTrigger?: number;
}

const CommentsTab = ({ selectedAgent, formatDate, refreshTrigger = 0 }: CommentsTabProps) => {
  const [comments, setComments] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(false);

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
  useEffect(() => {
    // Fetch comments when dialog opens and agent is selected
    // or when refreshTrigger changes (indicating a status update)
    if (selectedAgent) {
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
  }, [selectedAgent, refreshTrigger]);
  return (
    <div className="mt-0 p-0">
      <ScrollArea className="h-[300px] space-y-2">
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
                      <div className="bg-card p-2 rounded-lg shadow-sm">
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
    </div>
  );
};

export default CommentsTab;
