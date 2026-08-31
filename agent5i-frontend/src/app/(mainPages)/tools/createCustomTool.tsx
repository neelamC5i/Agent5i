/* eslint-disable @typescript-eslint/no-unused-vars */
"use client";

import React, { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import CustomToolDialog from "./customToolDialog";
import CustomToolsCard from "./customToolsCard";

interface Tool {
  tool_name: string;
  user_id: string;
  code: string;
}

const CreateCustomTool = () => {
  const [mainDialogOpen, setMainDialogOpen] = useState(false);

  return (
    <div className="mt-4">
      <div className="flex justify-between items-center mb-4">
        <h1 className="text-xl font-semibold">Create a Custom Tool</h1>
        <Dialog open={mainDialogOpen} onOpenChange={setMainDialogOpen}>
          <DialogTrigger asChild>
            <Button variant="default" onClick={() => setMainDialogOpen(true)} className="mr-4">
              + Create Tool
            </Button>
          </DialogTrigger>
          <CustomToolDialog
            mainDialogOpen={mainDialogOpen}
            setMainDialogOpen={setMainDialogOpen}
          />
        </Dialog>
      </div>
      <CustomToolsCard />
    </div>
  );
};

export default CreateCustomTool;
