/* eslint-disable @typescript-eslint/no-unused-vars */

import React, { useState, useEffect } from "react";
import { 
  getCustomTools, 
  getCustomToolById, 
  deleteCustomTool,
  type Tool as CustomTool
} from "@/app/services/customTools";
import { BASE_URL } from "@/app/services/config";

import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  DotsHorizontalIcon,
  Pencil2Icon,
  TrashIcon,
  PlayIcon,
} from "@radix-ui/react-icons";
import ToolsIcon from "@/components/icons/toolsicon";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import CustomToolDialog from "./customToolDialog";
import TryToolDialog from "./tryToolDialog";

// Using CustomTool type from the service

type ToolCode = {
  code: string;
  [key: string]: any;
};

const CustomToolsCard = () => {
  const [tools, setTools] = useState<CustomTool[]>([]);
  const [deletingTool, setDeletingTool] = useState<string | null>(null);
  const [selectedToolCode, setSelectedToolCode] = useState<string | null>(null);
  const [toolDialogOpen, setToolDialogOpen] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [toolToDelete, setToolToDelete] = useState<string | null>(null);
  const [filteredTools, setFilteredTools] = useState<CustomTool[]>([]);
  const [tryToolDialogOpen, setTryToolDialogOpen] = useState(false);
  const [selectedTool, setSelectedTool] = useState<CustomTool | null>(null);

  // New state for edit mode
  const [editMode, setEditMode] = useState(false);
  const [toolToEdit, setToolToEdit] = useState<CustomTool | null>(null);

  const GetTools = async () => {
    try {
      const fetchedTools = await getCustomTools();
      setTools(fetchedTools);
      setFilteredTools(fetchedTools);
    } catch (error) {
      console.error("Error fetching tools:", error);
    }
  };

  useEffect(() => {
    GetTools();

    const handleToolSaved = () => {
      GetTools();
    };

    window.addEventListener("toolsSaved", handleToolSaved);
    return () => {
      window.removeEventListener("toolsSaved", handleToolSaved);
    };
  }, []);

  const confirmDelete = (toolName: string) => {
    // Using setTimeout to ensure state updates properly
    setTimeout(() => {
      setToolToDelete(toolName);
      setShowDeleteConfirm(true);
    }, 0);
  };

  const handleDelete = async (toolName: string | null, id?: number) => {
    if (!toolName) return;

    setDeletingTool(toolName);

    try {
      // Find the tool with the matching name to get its ID
      const toolToDeleteObj = tools.find(
        (tool) => tool.name === toolName || tool.tool_name === toolName
      );

      if (!toolToDeleteObj) {
        console.error("Tool not found");
        return;
      }

      const success = await deleteCustomTool(toolToDeleteObj.id);

      if (success) {
        handleDeleteDialogClose();
        // Then update the tools list after a small delay
        setTimeout(() => {
          GetTools(); // Refresh the tools list
        }, 300);
      } else {
        console.error("Failed to delete tool");
        handleDeleteDialogClose();
      }
    } catch (error) {
      console.error("Error deleting tool:", error);
      handleDeleteDialogClose();
    } finally {
      setDeletingTool(null);
    }
  };

  const handleEdit = async (tool: CustomTool) => {
    try {
      // Fetch the latest tool details from the API
      const updatedTool = await getCustomToolById(tool.id);

      if (!updatedTool) {
        throw new Error(`Failed to fetch tool details`);
      }

      // Extract code from the updated tool information
      let codeToUse: string | ToolCode = updatedTool.code || "";

      if (typeof codeToUse === "string" && codeToUse.startsWith("{")) {
        try {
          const parsedCode: ToolCode = JSON.parse(codeToUse);
          if (parsedCode.code) {
            codeToUse = parsedCode.code;
          }
        } catch (e) {
          console.error("Failed to parse tool code:", e);
        }
      }

      // Set up edit mode with the updated tool data
      setSelectedToolCode(codeToUse as string);
      setEditMode(true);
      setToolToEdit(updatedTool);

      // Set dialog open after setting the code
      setTimeout(() => {
        setToolDialogOpen(true);
      }, 0);
    } catch (error) {
      console.error("Error fetching tool details:", error);
      // Fallback to using the existing tool data if API call fails
      let codeToUse: string | ToolCode = tool.code || "";

      if (typeof codeToUse === "string" && codeToUse.startsWith("{")) {
        try {
          const parsedCode: ToolCode = JSON.parse(codeToUse);
          if (parsedCode.code) {
            codeToUse = parsedCode.code;
          }
        } catch (e) {
          console.error("Failed to parse tool code:", e);
        }
      }

      // Ensure we have the required_inputs field properly populated for backwards compatibility
      const toolWithRequiredInputs = {
        ...tool,
        tool_name: tool.name || tool.tool_name || "",
        user_id: tool.user_id || "",
        required_inputs: tool.input_params || tool.required_inputs || [],
      };

      // Set up edit mode
      setSelectedToolCode(codeToUse as string);
      setEditMode(true);
      setToolToEdit(toolWithRequiredInputs);

      // Set dialog open after setting the code
      setTimeout(() => {
        setToolDialogOpen(true);
      }, 0);
    }
  };

  const handleTryTool = async (tool: CustomTool) => {
    try {
      // Fetch the latest tool details from the API
      const updatedTool = await getCustomToolById(tool.id);

      if (!updatedTool) {
        throw new Error(`Failed to fetch tool details`);
      }

      console.log("Updated Tool:", updatedTool);
      setSelectedTool(updatedTool);
      
      setTimeout(() => {
        setTryToolDialogOpen(true);
      }, 0);
    } catch (error) {
      console.error("Error fetching tool details:", error);
      // Fallback to using the existing tool data if API call fails
      setSelectedTool(tool);
      
      setTimeout(() => {
        setTryToolDialogOpen(true);
      }, 0);
    }
  };

  const handleDeleteDialogClose = () => {
    setShowDeleteConfirm(false);
    setTimeout(() => {
      setToolToDelete(null);
      setDeletingTool(null);
    }, 300);
  };

  const handleToolDialogClose = () => {
    setToolDialogOpen(false);
    setTimeout(() => {
      setSelectedToolCode(null);
      setEditMode(false);
      setToolToEdit(null);
    }, 300);
  };

  const handleTryToolDialogClose = () => {
    setTryToolDialogOpen(false);
    setTimeout(() => {
      setSelectedTool(null);
    }, 300);
  };

  // Format date to a more readable format
  const formatDate = (dateString: string) => {
    try {
      const date = new Date(dateString);
      return date.toLocaleDateString();
    } catch (error) {
      return "N/A";
    }
  };

  return (
    <div className="p-6">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 w-full">
        {filteredTools.map((tool) => (
          <Card
            key={tool.id}
            className="flex flex-col h-[180px] shadow-md rounded-xl border-2 bg-gradient-to-br from-transparent via-transparent to-primary/25 relative overflow-hidden"
          >
            <CardHeader className="flex flex-row justify-between items-start gap-3 pb-2">
              <div className="flex items-center space-x-2">
                <div className="bg-primary-foreground p-2 rounded-full">
                  <ToolsIcon className="w-6 h-6" />
                </div>
                <CardTitle className="text-lg font-bold">
                  {tool.name || tool.tool_name}
                </CardTitle>
              </div>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" className="h-8 w-8 p-0">
                    <DotsHorizontalIcon className="h-4 w-4" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem
                    className="flex items-center cursor-pointer"
                    onClick={() => handleTryTool(tool)}
                  >
                    <PlayIcon className="mr-2 h-4 w-4" />
                    <span>Try Me</span>
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    className="flex items-center cursor-pointer"
                    onClick={() => handleEdit(tool)}
                  >
                    <Pencil2Icon className="mr-2 h-4 w-4" />
                    <span>Edit</span>
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    className="flex items-center cursor-pointer text-red-600 hover:text-red-700"
                    onClick={() =>
                      confirmDelete(tool.name || tool.tool_name || "")
                    }
                  >
                    <TrashIcon className="mr-2 h-4 w-4" />
                    <span>Delete</span>
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </CardHeader>
            <CardContent className="flex flex-col flex-1">
              <p className="text-sm text-muted-foreground line-clamp-2">
                {tool.description || "No description"}
              </p>
              <div className="mt-auto flex justify-between items-center text-xs text-muted-foreground">
                <span>Created: {formatDate(tool.created_on)}</span>
                <span className="capitalize">{tool.status}</span>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Custom Tool Dialog for Edit */}
      <Dialog open={toolDialogOpen} onOpenChange={handleToolDialogClose}>
        <CustomToolDialog
          mainDialogOpen={toolDialogOpen}
          setMainDialogOpen={handleToolDialogClose}
          initialCode={selectedToolCode}
          editMode={editMode}
          toolToEdit={
            toolToEdit
              ? {
                  ...toolToEdit,
                  tool_name: toolToEdit.tool_name ?? toolToEdit.name ?? "",
                  user_id: toolToEdit.user_id ?? "",
                  code: toolToEdit.code ?? "",
                  created_by: toolToEdit.created_by
                    ? String(toolToEdit.created_by)
                    : "",
                }
              : null
          }
        />
      </Dialog>

      {/* Try Tool Dialog */}
      <Dialog open={tryToolDialogOpen} onOpenChange={handleTryToolDialogClose}>
        {selectedTool && (
          <TryToolDialog
            open={tryToolDialogOpen}
            onClose={handleTryToolDialogClose}
            tool={{
              code:
                typeof selectedTool.code === "string" ? selectedTool.code : "",
              tool_name: selectedTool.name || selectedTool.tool_name || "",
              required_inputs: selectedTool.input_params,
            }}
          />
        )}
      </Dialog>

      {/* Delete Confirmation Dialog */}
      <Dialog
        open={showDeleteConfirm}
        onOpenChange={(open) => {
          if (!open) handleDeleteDialogClose();
        }}
      >
        <DialogContent>
          <DialogTitle>Are you absolutely sure?</DialogTitle>
          <DialogDescription>
            This action cannot be undone. This will delete the selected tool.
          </DialogDescription>
          <div className="flex justify-end space-x-2 mt-4">
            <Button
              variant="outline"
              onClick={handleDeleteDialogClose}
              className="bg-background hover:bg-muted"
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={() => handleDelete(toolToDelete)}
              disabled={deletingTool !== null}
            >
              {deletingTool === toolToDelete ? "Deleting..." : "Delete"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default CustomToolsCard;
