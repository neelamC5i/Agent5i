"use client";

import React, { useState } from "react";
import {
  ResumeIcon,
  TrashIcon,
  DiscIcon,
  Pencil2Icon,
  BarChartIcon,
  Share2Icon,
  ExitIcon,
  TimerIcon,
  DotsVerticalIcon,
  ClipboardCopyIcon
} from "@radix-ui/react-icons";
import { useToast } from "@/hooks/use-toast";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import { deleteRecipe, exicuteRecipe, moveRecipe, createRecipe } from "@/app/services/recipe";
import SchedularDialog from "../active/scheduleRecipeDialog";
import { useRouter } from "next/navigation";
import DeleteDialog from "./DeleteDialog";
import ShareRecipe from "./shareRecipe";

interface RecipeItem {
  selectedRecipe: any;
  exicutionRecipe: string;
  setExicutionRecipe: (state: string) => void;
  setApiStatus: React.Dispatch<React.SetStateAction<boolean>>;
  permissionList: any;
  type: string;
  folderList?: any[];
  usersList?: any[];
  onScheduleClick?: () => void;
  hideSchedulerDialog?: boolean;
}

const menuItemClass =
  "flex items-center gap-3 cursor-pointer text-sm font-semibold";

const SelectMore = ({
  selectedRecipe,
  setApiStatus,
  type,
  exicutionRecipe = "",
  setExicutionRecipe,
  permissionList,
  usersList,
  folderList = [],
  onScheduleClick,
  hideSchedulerDialog = false,
}: RecipeItem) => {
  const { toast } = useToast();
  const [openScheduler, setOpenScheduler] = useState(false);
  const router = useRouter();
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [open, setOpen] = useState(false);
  const [openShare, setOpenShare] = useState(false);

  const recipePermissions = permissionList?.["recipe"];
  const isRunning = exicutionRecipe === selectedRecipe?.name;

  const closeMenu = () => setOpen(false);

  const handleExicuteRecipe = async () => {
    const recipe = selectedRecipe?.name || "";
    closeMenu();
    setExicutionRecipe(recipe);
    const formData = new FormData();
    const payload = JSON.stringify({
      id: selectedRecipe?.id
    });
    formData.append("data", payload);

    toast({
      title: "Orchestrator Started",
      description: "The Orchestrator is running.",
      variant: "success",
      duration: 4000
    });

    exicuteRecipe(formData)
      .then(async (response) => {
        if (!response.ok) {
          const result = await response.json();
          if (result?.detail) {
            toast({
              title: "Error",
              description: result?.detail,
              variant: "destructive",
              duration: 5000
            });
          }
        }
      })
      .catch(error => {
        toast({
          title: "Execution Failed",
          description: "There was an error starting the Orchestrator.",
          variant: "destructive",
          duration: 5000
        });
        console.error("Error executing orchestrator:", error);
      }).finally(() => {
        setExicutionRecipe("");
      });
  };

  const handleDelete = async () => {
    setShowDeleteConfirm(false);
    const payload = JSON.stringify({
      id: selectedRecipe?.id
    });
    closeMenu();
    try {
      const response = await deleteRecipe(payload);
      if (response.ok) {
        setApiStatus(true);
        toast({
          title: "Deleted Successfully",
          description: "The Orchestrator has been Deleted successfully.",
          variant: "success",
          duration: 2000
        });
      } else {
        toast({
          title: "Deletion Failed",
          description: "There was an error Deleting the Orchestrator.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Execution Failed",
        description: "There was an error executing the Orchestrator.",
        variant: "destructive",
        duration: 2000
      });
    }
  };

  const handleMoveRacipe = async (enviornment: string) => {
    const payload = JSON.stringify({
      id: selectedRecipe?.id,
      move_to: enviornment
    });
    closeMenu();
    try {
      const response = await moveRecipe(payload);
      if (response.ok) {
        setApiStatus(true);
        toast({
          title: "Moved Successfully",
          description: "The Orchestrator has been move to." + enviornment,
          variant: "success",
          duration: 2000
        });
      } else {
        toast({
          title: " Failed",
          description: "There was an error while moving Orchestrator.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: " Failed",
        description: "There was an error while moving Orchestrator.",
        variant: "destructive"
      });
    }
  };

  const moveToFolder = async (folderName: string) => {
    const payload = JSON.stringify({
      id: selectedRecipe?.id,
      move_folder: folderName
    });
    closeMenu();
    try {
      const response = await moveRecipe(payload);
      if (response.ok) {
        setApiStatus(true);
        toast({
          title: "Moved Successfully",
          description: "The Orchestrator has been move to." + folderName,
          variant: "success",
          duration: 2000
        });
      } else {
        toast({
          title: " Failed",
          description: "There was an error while moving Orchestrator.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: " Failed",
        description: "There was an error while moving recipe.",
        variant: "destructive",
        duration: 2000
      });
    }
  };

  const handleCloneOrchestrator = async () => {
    const timestamp = new Date().toISOString().replace(/[-:]/g, '').substring(0, 15);
    const uniqueCloneName = `${selectedRecipe?.name} (Clone-${timestamp})`;

    const clonePayload = JSON.stringify({
      name: uniqueCloneName,
      description: `${selectedRecipe?.description || ""} (Cloned from ${selectedRecipe?.name})`,
      workflow: {
        nodes: selectedRecipe?.workflow?.nodes || [],
        edges: selectedRecipe?.workflow?.edges || [],
        stickyNotes: selectedRecipe?.workflow?.stickyNotes || []
      },
      execution_method: "manual"
    });

    closeMenu();

    try {
      const response = await createRecipe(clonePayload);

      if (response.ok) {
        const result = await response.json();
        const newRecipeId = result?.id;

        toast({
          title: "Clone Created",
          description: "Successfully cloned Orchestrator",
          variant: "success",
          duration: 3000
        });

        if (newRecipeId) {
          router.push(`/recipe/inactive/edit/${newRecipeId}`);
        } else {
          setApiStatus(true);
          router.push('/recipe/inactive');
        }
      } else {
        toast({
          title: "Clone Failed",
          description: "There was an error cloning the Orchestrator",
          variant: "destructive",
          duration: 5000
        });
      }
    } catch (error) {
      console.error("Error cloning Orchestrator:", error);
      toast({
        title: "Clone Failed",
        description: "There was an error cloning the Orchestrator",
        variant: "destructive",
        duration: 5000
      });
    }
  };

  return (
    <>
      <DropdownMenu open={open} onOpenChange={setOpen}>
        <DropdownMenuTrigger asChild>
          <button
            type="button"
            className="inline-flex items-center justify-center rounded-md p-1 hover:bg-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            aria-label="Orchestrator actions"
          >
            <DotsVerticalIcon className="w-6 h-6" />
          </button>
        </DropdownMenuTrigger>

        <DropdownMenuContent align="end" className="w-56">
          {type === "active" ? (
            <>
              {isRunning ? (
                <DropdownMenuItem disabled className={menuItemClass}>
                  <DiscIcon width="24" height="24" color="orange" />
                  <span>Running..</span>
                </DropdownMenuItem>
              ) : (
                <DropdownMenuItem className={menuItemClass} onSelect={handleExicuteRecipe}>
                  <ResumeIcon width="24" height="20" />
                  <span>Start Orchestrator</span>
                </DropdownMenuItem>
              )}
              <DropdownMenuItem
                className={menuItemClass}
                onSelect={() => {
                  closeMenu();
                  if (onScheduleClick) {
                    onScheduleClick();
                  } else {
                    setOpenScheduler(true);
                  }
                }}
              >
                <TimerIcon width="20" height="20" />
                <span>Schedule Orchestrator</span>
              </DropdownMenuItem>
              <DropdownMenuItem
                className={menuItemClass}
                onSelect={() => router.push(`/recipe/active/flowhistory/${selectedRecipe?.id}`)}
              >
                <BarChartIcon width="24" height="20" />
                <span>Flow Analysis</span>
              </DropdownMenuItem>
              <DropdownMenuItem
                className={menuItemClass}
                onSelect={() => handleMoveRacipe("inactive")}
              >
                <ExitIcon width="20" height="20" />
                <span>Move to Inactive</span>
              </DropdownMenuItem>
            </>
          ) : (
            <>
              {isRunning ? (
                <DropdownMenuItem disabled className={menuItemClass}>
                  <DiscIcon width="24" height="24" color="orange" />
                  <span>Running..</span>
                </DropdownMenuItem>
              ) : (
                <DropdownMenuItem className={menuItemClass} onSelect={handleExicuteRecipe}>
                  <ResumeIcon width="24" height="20" />
                  <span>Start Orchestrator</span>
                </DropdownMenuItem>
              )}
              {recipePermissions?.includes("change_recipe") && (
                <DropdownMenuItem
                  className={menuItemClass}
                  onSelect={() => router.push(`/recipe/inactive/edit/${selectedRecipe?.id}`)}
                >
                  <Pencil2Icon width="24" height="20" />
                  <span>Edit</span>
                </DropdownMenuItem>
              )}
              <DropdownMenuItem className={menuItemClass} onSelect={handleCloneOrchestrator}>
                <ClipboardCopyIcon width="24" height="20" />
                <span>Clone Orchestrator</span>
              </DropdownMenuItem>
              {folderList.length > 0 && (
                <DropdownMenuSub>
                  <DropdownMenuSubTrigger className={menuItemClass}>
                    <ExitIcon width="20" height="20" />
                    <span>Move</span>
                  </DropdownMenuSubTrigger>
                  <DropdownMenuSubContent>
                    {folderList.map((folder: { name: string }, index: number) => (
                      <DropdownMenuItem
                        key={folder.name ?? index}
                        className={menuItemClass}
                        onSelect={() => moveToFolder(folder.name)}
                      >
                        <svg
                          xmlns="http://www.w3.org/2000/svg"
                          width="20"
                          height="20"
                          viewBox="0 0 24 24"
                          fill="#FFEB99"
                          className="shrink-0"
                        >
                          <path d="M3 7H10L12 9H21V19H3V7Z" />
                        </svg>
                        <span>{folder.name}</span>
                      </DropdownMenuItem>
                    ))}
                  </DropdownMenuSubContent>
                </DropdownMenuSub>
              )}
              <DropdownMenuItem
                className={menuItemClass}
                onSelect={() => router.push(`/recipe/inactive/flowhistory/${selectedRecipe?.id}`)}
              >
                <BarChartIcon width="24" height="20" />
                <span>Flow Analysis</span>
              </DropdownMenuItem>
              <DropdownMenuItem
                className={menuItemClass}
                onSelect={() => {
                  closeMenu();
                  setOpenShare(true);
                }}
              >
                <Share2Icon width="24" height="20" />
                <span>Share</span>
              </DropdownMenuItem>
              <DropdownMenuItem
                className={menuItemClass}
                onSelect={() => handleMoveRacipe("active")}
              >
                <ExitIcon width="24" height="20" />
                <span>Move to Active</span>
              </DropdownMenuItem>
              {recipePermissions?.includes("delete_recipe") && (
                <DropdownMenuItem
                  className={`${menuItemClass} text-destructive focus:text-destructive`}
                  onSelect={() => setShowDeleteConfirm(true)}
                >
                  <TrashIcon width="24" height="24" color="red" />
                  <span>Delete Orchestrator</span>
                </DropdownMenuItem>
              )}
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>

      <ShareRecipe
        dialogOpen={openShare}
        handleClose={() => {
          setOpenShare(false);
        }}
        selectedRecipe={selectedRecipe}
        usersList={usersList}
      />

      {!hideSchedulerDialog && (
        <SchedularDialog
          openScheduler={openScheduler}
          setOpenScheduler={setOpenScheduler}
          selectedRecipe={selectedRecipe}
          setApiStatus={setApiStatus}
        />
      )}

      <DeleteDialog
        title={"Are you absolutely sure?"}
        description={"This action cannot be undone. This will delete the selected orchestrator."}
        deleteDialogOpen={showDeleteConfirm}
        setDeleteDialogOpen={setShowDeleteConfirm}
        confirmDelete={handleDelete}
        cancelDelete={() => setShowDeleteConfirm(false)}
      />
    </>
  );
};

export default SelectMore;
