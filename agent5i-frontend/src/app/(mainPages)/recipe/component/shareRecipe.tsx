import {  shareRecipe } from "@/app/services/recipe";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";
// import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import React, {  useState } from "react";
import { useToast } from "@/hooks/use-toast";

const ShareRecipe = ({ dialogOpen, handleClose, selectedRecipe, usersList=[] }: any) => {
  const [userName, setUserName] = useState("");
  const [message, setMessage] = useState("");
  // const [allGroup, setAllGroup] = useState<any[]>([]);
  const { toast } = useToast();

  
  const handleUserName = (value: string) => {
    setUserName(value);
  };
  const handleSubmit = () => {
    if (!userName) {
      toast({
        title: "Error!",
        description: "Please select a user to share Orchestrator.",
        variant: "destructive",
        duration: 2000
      });

      return;
    }
    const raw = JSON.stringify({
      receiver: userName,
      recipe: selectedRecipe?.id,
      msg: message,
      type: "recipe"
    });

    shareRecipe(raw).then(() => {
      toast({
        title: "Success",
        description: "Orchestrator Successfully shared",
        variant: "success",
        duration: 2000
      });
      handleClose();
    });
  };
  return (
    <>
      <Dialog open={dialogOpen} onOpenChange={handleClose}>
        <DialogContent className="sm:max-w-[425px] ">
          <DialogHeader>
            <DialogTitle className=" font-bold text-xl">Share this Orchestrator</DialogTitle>
            <DialogDescription>Share your Orchestrator by entering the required details below.</DialogDescription>
          </DialogHeader>
          <div className="text-sm flex flex-col gap-4 py-4 z-[100]">
            <Select onValueChange={(value) => handleUserName(value)}>
              <SelectTrigger className="bg-primary-foreground w-full text-sm  p-2" >
                <SelectValue placeholder="Select user" />
              </SelectTrigger>
              <SelectContent className="max-h-[300px] overflow-y-auto">
                {usersList?.map((userData: any) => (
                  <SelectItem key={userData.id} value={userData.id}>
                    {userData.email}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <div>
              <input
                id="comment"
                name="comment"
                placeholder="Comments"
                className="w-full text-sm border-b-primary rounded-md bg-primary-foreground focus-visible:outline-none focus-visible:border-b-2 p-2"
                onChange={(e) => setMessage(e.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              type="submit"
              onClick={(e) => {
                e.preventDefault();
                handleSubmit();
              }}
            >
              Share
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
};

export default ShareRecipe;
