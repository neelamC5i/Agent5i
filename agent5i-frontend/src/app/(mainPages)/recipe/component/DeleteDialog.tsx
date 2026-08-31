import { Button } from "@/components/ui/button";
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";

import React from "react";

const DeleteDialog = ({
    title = "Are you absolutely sure?",
    description = "This action cannot be undone.",
    deleteDialogOpen,
    setDeleteDialogOpen,
    confirmDelete,
    cancelDelete,
}: any) => {
    return (
        <Dialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
            <DialogContent className="sm:max-w-[425px] bg-popover">
                <DialogHeader>
                    <DialogTitle className="text-muted-foreground font-bold text-xl ">
                        {title}
                    </DialogTitle>
                    <DialogDescription>{description}</DialogDescription>
                </DialogHeader>
                <DialogFooter>
                    <Button variant={"ghost"} onClick={() => cancelDelete()}>
                        Cancel
                    </Button>
                    <Button onClick={() => confirmDelete()}>Delete</Button>
                </DialogFooter>
            </DialogContent>
        </Dialog>
    );
};

export default DeleteDialog;
