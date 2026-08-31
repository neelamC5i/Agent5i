import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import React, { useState } from "react";

const PublishAgentDialog = ({
  title = "Publish Agent",
  description = "Your agent will be submitted for review before publishing.",
  publishDialogOpen,
  setPublishDialogOpen,
  confirmPublish,
  cancelPublish
}: any) => {
  const [comments, setComments] = useState("");

  return (
    <Dialog open={publishDialogOpen} onOpenChange={setPublishDialogOpen}>
      <DialogContent className="sm:max-w-[500px] bg-popover">
        <DialogHeader>
          <DialogTitle className="text-muted-foreground font-bold text-xl">{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <div className="py-4">
          <Label htmlFor="comments" className="text-sm font-medium">
            Comments (optional)
          </Label>
          <Textarea
            id="comments"
            placeholder="Add any comments or notes about this agent submission"
            className="mt-2"
            value={comments}
            onChange={(e) => setComments(e.target.value)}
            rows={4}
          />
        </div>
        <DialogFooter>
          <Button variant={"ghost"} onClick={() => cancelPublish()}>
            Cancel
          </Button>
          <Button onClick={() => confirmPublish(comments)}>Submit for Publishing</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default PublishAgentDialog;
