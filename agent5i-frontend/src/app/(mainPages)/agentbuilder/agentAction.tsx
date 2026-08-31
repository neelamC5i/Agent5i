"use client";
import { Pencil2Icon, TrashIcon } from "@radix-ui/react-icons";
import DeleteAgentDialog from "./deleteAgentDialog";
import PublishAgentDialog from "./publishAgentDialog";
import { useState } from "react";
import { useToast } from "@/hooks/use-toast";
import { deleteAgent, publishAgent } from "@/app/services/agentbuilder";
import { useRouter } from "next/navigation";
import AgenBuilderIcon from "@/components/icons/agentBuilderIcon";
import { RocketIcon } from "lucide-react";
// import { cookieUtils } from "@/lib/cookieUtils";

const AgentAction = ({ setApiStatus, selectedAgent, setIsEdit, setParsedData, setIsOpen, apiStatus }: any) => {
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [showPublishDialog, setShowPublishDialog] = useState(false);

  const router = useRouter();
  const { toast } = useToast();
  const handleNav = (agent: any, name: string, field: any, inputName: any, title: any, placeholder: any) => {
    const agentWithType = {
      ...agent,
      agent_type: "custom",
      mcp_tools: agent.mcp_tools || [],
      use_mcp_tools: agent.use_mcp_tools || false,
      skills: agent.skills || [],
      guardrails: agent.guardrails || null
    };
    sessionStorage.setItem("field_type", field);
    sessionStorage.setItem("inputName", inputName);
    sessionStorage.setItem("placeholder", placeholder);
    sessionStorage.setItem("title", title);
    sessionStorage.setItem("agent", JSON.stringify(agentWithType));
    router.push(`/agent/${name}`);
  };
  const handleDelete = async () => {
    setShowDeleteConfirm(false);

    try {
      const response = await deleteAgent(selectedAgent?.id);
      if (response.ok) {
        setApiStatus(!apiStatus);
        toast({
          title: "Deleted Successfully",
          description: "The Agent has been Deleted successfully.",
          variant: "success",
          duration: 2000
        });
      } else {
        toast({
          title: "Deletion Failed",
          description: "There was an error Deleting the Agent.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Execution Failed",
        description: "There was an error executing the Agent.",
        variant: "destructive",
        duration: 2000
      });
    }
  };
  const handleEdit = () => {
    setIsEdit(true);
    setParsedData(selectedAgent);
    setIsOpen(true);
  };
  const handlePublish = () => {
    setShowPublishDialog(true);
  };
  // Function to handle form submission with comments
  const submitPublish = async (comments: string) => {
    setShowPublishDialog(false);

    try {
      const payload = {
        status_from: selectedAgent?.status || "inactive",
        status_to: "pending",
        comments: comments
      };

      const response = await publishAgent(selectedAgent?.id, payload);

      if (response.ok) {
        // Update API status to refresh the list
        setApiStatus(!apiStatus);
        toast({
          title: "Agent Submitted for Publishing",
          description: "Your agent has been submitted for review.",
          variant: "success",
          duration: 2000
        });
      } else {
        toast({
          title: "Submission Failed",
          description: "There was an error submitting the agent for publishing.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Submission Failed",
        description: "An unexpected error occurred while publishing the agent.",
        variant: "destructive",
        duration: 2000
      });
      console.error("Error publishing agent:", error);
    }
  };

  return (
    <div>
      <ul>
        <li
          className="flex items-center space-x-8 cursor-pointer transition-all hover:bg-accent p-1"
          onClick={() =>
            handleNav(
              selectedAgent,
              selectedAgent.name,
              selectedAgent.input_params.map((input: any) => input.field_type),
              selectedAgent.input_params.map((input: any) => input.name),
              selectedAgent.input_params.map((input: any) => input.title),
              selectedAgent.input_params.map((input: any) => input.placeholder)
            )
          }
        >
          <AgenBuilderIcon className="w-6 h-6" />
          <span className="text-1lg font-semibold">Try Me</span>
        </li>
        <li
          className="flex items-center space-x-8 cursor-pointer transition-all hover:bg-accent p-1"
          onClick={handleEdit}
        >
          <Pencil2Icon width="24" height="20" />
          <span className="text-1lg font-semibold">Edit</span>
        </li>
        <li
          className="flex items-center space-x-8 cursor-pointer transition-all hover:bg-accent p-1"
          onClick={handlePublish}
        >
          <RocketIcon className="w-6 h-6" />
          <span className="text-1lg font-semibold">Publish Agent</span>
        </li>

        <li
          className="flex items-center space-x-8 cursor-pointer transition-all hover:bg-accent p-1"
          onClick={() => setShowDeleteConfirm(true)}
        >
          <TrashIcon width="24" height="24" color="red" />
          <span className="text-1lg font-semibold">Delete Agent</span>
        </li>
      </ul>
      <DeleteAgentDialog
        title={"Are you absolutely sure?"}
        description={"This action cannot be undone. This will delete the selected Agent."}
        deleteDialogOpen={showDeleteConfirm}
        setDeleteDialogOpen={setShowDeleteConfirm}
        confirmDelete={handleDelete}
        cancelDelete={() => setShowDeleteConfirm(false)}
      />{" "}
      <PublishAgentDialog
        title={"Publish Agent"}
        description={"Please add any comments before submitting this agent for review."}
        publishDialogOpen={showPublishDialog}
        setPublishDialogOpen={setShowPublishDialog}
        confirmPublish={submitPublish}
        cancelPublish={() => setShowPublishDialog(false)}
      />
    </div>
  );
};
export default AgentAction;
