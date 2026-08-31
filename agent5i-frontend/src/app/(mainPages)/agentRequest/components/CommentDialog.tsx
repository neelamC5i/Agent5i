import React, { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

interface CommentDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  actionType: "approve" | "reject";
  onSubmit: (comment: string) => void;
}

const CommentDialog = ({ isOpen, onOpenChange, actionType, onSubmit }: CommentDialogProps) => {
  const [comment, setComment] = useState("");

  const handleSubmit = () => {
    onSubmit(comment);
    setComment("");
  };

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle>{actionType === "approve" ? "Approve Agent" : "Reject Agent"}</DialogTitle>
        </DialogHeader>

        <div
          className={`rounded-xl overflow-hidden shadow-sm ${
            actionType === "approve" ? "bg-green-50/50 dark:bg-green-900/10" : "bg-red-50/50 dark:bg-red-900/10"
          }`}
        >
          <div
            className={`flex items-center p-3 border-b ${
              actionType === "approve"
                ? "border-green-200 dark:border-green-800/30"
                : "border-red-200 dark:border-red-800/30"
            }`}
          >
            <div
              className={`w-8 h-8 rounded-full flex items-center justify-center mr-3 ${
                actionType === "approve"
                  ? "bg-green-100 text-green-600 dark:bg-green-900/30 dark:text-green-400"
                  : "bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400"
              }`}
            >
              {actionType === "approve" ? (
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M20 6 9 17l-5-5"></path>
                </svg>
              ) : (
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M18 6 6 18"></path>
                  <path d="m6 6 12 12"></path>
                </svg>
              )}
            </div>
            <div>
              <Label htmlFor="comment" className="text-base font-medium block">
                {actionType === "approve" ? "Approval" : "Rejection"} Comment
              </Label>
              <p className="text-xs text-muted-foreground mt-0.5">
                {actionType === "approve"
                  ? "Add a comment to explain why you're approving this agent"
                  : "Please provide details about why this agent is being rejected"}
              </p>
            </div>
          </div>

          <div className="p-3">
            <div className="bg-white dark:bg-gray-800 rounded-lg border shadow-sm">
              <Textarea
                id="comment"
                placeholder={`Add your ${actionType === "approve" ? "approval" : "rejection"} comments here...`}
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                className="min-h-[100px] border-none focus-visible:ring-0 focus-visible:ring-offset-0 p-3 text-base"
              />
            </div>
            <div className="flex items-center gap-2 mt-3 text-sm text-muted-foreground">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="12"
                height="12"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <circle cx="12" cy="12" r="10" />
                <line x1="12" y1="8" x2="12" y2="12" />
                <line x1="12" y1="16" x2="12.01" y2="16" />
              </svg>
              <p className="text-xs">
                {actionType === "approve"
                  ? "This comment will be visible to the agent creator and other reviewers."
                  : "This feedback helps the creator understand what needs to be changed."}
              </p>
            </div>
          </div>
        </div>

        <DialogFooter className="gap-2 sm:gap-0">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            variant={actionType === "approve" ? "default" : "destructive"}
            onClick={handleSubmit}
            className={actionType === "approve" ? "bg-green-600 hover:bg-green-700 dark:bg-green-700" : ""}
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
              <path d="M5 12h14" />
              <path d="m12 5 7 7-7 7" />
            </svg>
            Confirm {actionType === "approve" ? "Approval" : "Rejection"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default CommentDialog;
