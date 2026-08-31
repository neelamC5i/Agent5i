"use client";

import React, { useEffect, useState } from "react";
import { useToast } from "@/hooks/use-toast";

import { useRouter } from "next/navigation";
import CreateFolderDialog from "./createfolderDialog";
// import {
//     ContextMenu,
//     ContextMenuContent,
//     ContextMenuItem,
//     ContextMenuTrigger,
// } from "@/components/ui/context-menu";
import { PlusIcon, TrashIcon } from "@radix-ui/react-icons";
// import { Separator } from "@/components/ui/separator";
import { deleteFolder, getFolders } from "@/app/services/folders";
import { Button } from "@/components/ui/button";

import { Tooltip, TooltipContent, TooltipProvider } from "@/components/ui/tooltip";
import { TooltipTrigger } from "@radix-ui/react-tooltip";
import DeleteDialog from "../DeleteDialog";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Edit2Icon } from "lucide-react";
import RenameDialog from "./RenameDialog";

type FolderItem = {
  id: number;
  name: string;
  description?: string;
};

type FoldersProps = {
  setApiStatus?: (v: boolean) => void;
  folders?: FolderItem[];
};

const Folders = ({ setApiStatus, folders: sharedFolders }: FoldersProps) => {
  const { toast } = useToast();
  // const pathname = usePathname();

  const router = useRouter();
  const [folderDialog, setFolderDialog] = useState(false);
  const [folderList, setFolderList] = useState<FolderItem[]>([]);
  const [folderApiStatus, setFolderApiStatus] = useState(false);

  const [deleteDialog, setDeleteDialog] = useState(false);
  const [renameDialog, setRenameDialog] = useState(false);
  const [selectedFolder, setSelectedFolder] = useState<any>(null);

  const [popoverOpen, setPopoverOpen] = useState(false);
  const [position, setPosition] = useState({ x: 0, y: 0 });

  const handleContextMenu = (event: React.MouseEvent, folder: any) => {
    event.preventDefault(); // Prevent the default right-click menu
    setSelectedFolder(folder);
    setPosition({ x: event.clientX, y: event.clientY });
    setPopoverOpen(true); // Open the popover
  };

  const handleClick = (name: string) => {
    router.push(`/recipe/inactive/${name}`);
  };
  // const handleRename = (id: any) => {
  //     console.log(id);
  // };
  const handleDelete = async () => {
    if (!selectedFolder) return;

    const payload = JSON.stringify({
      id: selectedFolder?.id
    });

    try {
      const response = await deleteFolder(payload);
      if (response.ok) {
        setFolderApiStatus(!folderApiStatus);
        router.push("/recipe/inactive");
        setApiStatus?.(true);
        toast({
          title: "Deleted Successfully",
          description: "The folder has been Deleted successfully.",
          variant: "success",
          duration: 2000
        });
      } else {
        toast({
          title: "Deletion Failed",
          description: "There was an error Deleting the folder.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Deletion Failed",
        description: "There was an error Deleting the folder.",
        variant: "destructive",
        duration: 2000
      });
    }
    setDeleteDialog(false);
    setSelectedFolder(null);
    setPopoverOpen(false);
  };
  const cancelDelete = () => {
    setSelectedFolder(null);
    setDeleteDialog(false);
    setPopoverOpen(false);
  };

  useEffect(() => {
    if (sharedFolders !== undefined) {
      setFolderList(sharedFolders);
      return;
    }
    getFolders()
      .then((response) => {
        setFolderList(response);
      })
      .catch((error) => {
        setFolderList([]);
        console.error("Error fetching folders:", error);
      });
  }, [folderApiStatus, sharedFolders]);

  return (
    <div className="border-r-2 min-h-[93vh] p-4 bg-card shadow-xl">
      <div>
        <div className="text-primary font-bold text-md  border-b"> Folders</div>
        <div className="flex pt-3 justify-between items-center ">
          <Button
            variant="link"
            onClick={() => {
              router.push("/recipe/inactive");
              setApiStatus?.(true);
            }}
          >
            All Orchestrator
          </Button>

          <TooltipProvider>
            <Tooltip>
              <TooltipTrigger asChild>
                <PlusIcon width="24" height="24" className=" cursor-pointer" onClick={() => setFolderDialog(true)} />
              </TooltipTrigger>
              <TooltipContent className="p-1 bg-gray-400" arrowPadding={3}>
                <p className="text-sm">Create Folder</p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>
        </div>
        <div className="min-w-40 max-w-40">
          {folderList?.map((folder: any, index: number) => (
            <div
              key={index}
              onContextMenu={(e) => {
                handleContextMenu(e, folder);
              }}
              onClick={() => handleClick(folder.name)}
              className="relative"
            >
              <div className="flex items-center gap-4 cursor-pointer transition-all hover:bg-accent">
                <div>
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="32"
                    height="32"
                    viewBox="0 0 24 24"
                    fill="#ffffff"
                    stroke="#6e6e6e"
                    strokeWidth="1"
                  >
                    <path d="M3 7H10L12 9H21V19H3V7Z" />
                  </svg>
                </div>

                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <div className="overflow-hidden text-ellipsis text-nowrap ">
                        <span className="text-2lg  ">{folder.name}</span>
                      </div>
                    </TooltipTrigger>
                    <TooltipContent className="p-1 bg-gray-400" arrowPadding={3}>
                      <p className="text-sm">{folder.name}</p>
                    </TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              </div>
            </div>
          ))}

          <Popover open={popoverOpen} onOpenChange={setPopoverOpen}>
            <PopoverTrigger asChild>
              <div
                style={{
                  position: "absolute",
                  top: position.y,
                  left: position.x + 100,
                  zIndex: 1000,
                  height: 1, // Minimal height to position the popover
                  width: 1 // Minimal width to position the popover
                }}
              />
            </PopoverTrigger>
            <PopoverContent className="w-40 p-1">
              <div className="flex flex-col">
                <Button
                  variant="ghost"
                  className="outline-none justify-start"
                  onClick={() => {
                    setDeleteDialog(true);
                  }}
                >
                  <TrashIcon width="24" height="24" className="mr-2" color="red" /> Delete
                </Button>
                <hr />
                <Button
                  variant="ghost"
                  className="outline-none justify-start"
                  onClick={() => {
                    setRenameDialog(true);
                    setPopoverOpen(false);
                  }}
                >
                  <Edit2Icon width="20" height="20" className="mr-2" /> Edit
                </Button>
              </div>
            </PopoverContent>
          </Popover>
        </div>
      </div>

      {selectedFolder && (
        <DeleteDialog
          title={"Are you absolutely sure?"}
          description={"This action cannot be undone. This will delete the selected folder."}
          deleteDialogOpen={deleteDialog}
          setDeleteDialogOpen={setDeleteDialog}
          confirmDelete={handleDelete}
          cancelDelete={cancelDelete}
        />
      )}

      {selectedFolder && (
        <RenameDialog
          dialogOpen={renameDialog}
          setDialogOpen={setRenameDialog}
          selectedFolder={selectedFolder}
          setApiStatus={setFolderApiStatus}
          folderApiStatus={folderApiStatus}
        />
      )}

      <CreateFolderDialog
        dialogOpen={folderDialog}
        setDialogOpen={setFolderDialog}
        setApiStatus={setFolderApiStatus}
        folderApiStatus={folderApiStatus}
      />
    </div>
  );
};

export default Folders;
