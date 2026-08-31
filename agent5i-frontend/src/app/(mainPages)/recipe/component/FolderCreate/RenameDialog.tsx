"use client";
import React, { useState } from "react";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useRouter } from "next/navigation";
import { useToast } from "@/hooks/use-toast";
import { Toaster } from "@/components/ui/toaster";
import {  updateFolder } from "@/app/services/folders";

const RenameDialog = ({ dialogOpen, setDialogOpen, selectedFolder, setApiStatus, folderApiStatus }: any) => {
  const router = useRouter();
  const { toast } = useToast();
    
  // const [isSubmitted, setIsSubmitted] = useState(true);
  const [formData, setFormData] = useState({
    name: selectedFolder?.name,
    description: selectedFolder?.description
  });

  const handleSubmit = async () => {
    if (!formData.name.trim()) {
      toast({
        title: "Something went wrong!",
        description: "Folder name can not be empty",
        variant: "destructive",
        duration: 2000
      });
      return;
    }
    const recipePayload = JSON.stringify({
      id:selectedFolder?.id,
      name: formData?.name,
      description: formData?.description
    });

    try {
      const response = await updateFolder(recipePayload);
      const result = await response.json();
      if (response.ok) {
        setApiStatus(!folderApiStatus);
        setDialogOpen(false);
        toast({
          title: "Folder updated Successfully",
          description: "The Folder has been updated successfully.",
          variant: "success",
          duration: 2000
        });
        router.push("/recipe/inactive");
      } else {
        toast({
          title: "Failed to update",
          description: result?.name.toString(),
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Failed to update",
        description: "There was an error updating the folder.",
        variant: "destructive",
        duration: 2000
      });
    }
  };
  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    const updatedValue = name === "name" ? value : value;
    setFormData((prev) => ({ ...prev, [name]: updatedValue }));
  };
  const handleClose = (isOpen: boolean) => {
    setDialogOpen(isOpen);
  };

  return (
    <div>
      <Toaster />
      <Dialog open={dialogOpen} onOpenChange={handleClose}>
        <DialogContent className="sm:max-w-[425px] bg-popover">
          <DialogHeader>
            <DialogTitle className="text-muted-foreground font-bold text-xl ">Edit Folder</DialogTitle>
            {/* <DialogDescription>Save your workflow by entering the required details below.</DialogDescription> */}
          </DialogHeader>
          <div className="text-sm flex flex-col gap-4 py-4">
            <div>
              <label htmlFor="name" className="text-right">
                Folder Name
              </label>
              <Input
                className="text-muted-foreground "
                id="name"
                name="name"
                value={formData.name}
                onChange={handleChange}
              />
            </div>
            <div>
              <label htmlFor="description" className="text-right">
                Description
              </label>
              <Input
                id="description"
                className="text-muted-foreground "
                name="description"
                value={formData.description}
                onChange={handleChange}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              type="submit"
              className="bg-primary rounded-xl"
              onClick={(e) => {
                e.preventDefault();
                handleSubmit();
              }}
            >
              Update Folder
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default RenameDialog;
