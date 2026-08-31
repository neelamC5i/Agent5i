"use client";
import React, { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import AgenBuilderIcon from "@/components/icons/agentBuilderIcon";
import { DotsHorizontalIcon } from "@radix-ui/react-icons";
import TableSkeletonLoader from "@/components/StaticComponent/tableLoader";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogFooter
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/textarea";
import { getAgent, publishAgent } from "@/app/services/agentbuilder";
import AgentDetailDialog from "./agentDetailDialog";
import { MessageCircleQuestionIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useToast } from "@/hooks/use-toast";

interface PublishedAgentsProps {
  searchText?: string;
  onAgentMoved?: () => void; // Callback to refresh My Agents tab
}

export default function PublishedAgents({ searchText, onAgentMoved }: PublishedAgentsProps) {
  const [loading, setLoading] = useState(true);
  const [publishedAgentList, setPublishedAgentList] = useState<any>([]);
  const [filteredAgentList, setFilteredAgentList] = useState<any>([]);
  const [selectedAgent, setSelectedAgent] = useState<any>(null);
  const [isDetailOpen, setIsDetailOpen] = useState(false);
  const [isSubmitCommentOpen, setIsSubmitCommentOpen] = useState(false);
  const [commentText, setCommentText] = useState("");
  const { toast } = useToast();
  const router = useRouter();
  // Handle search functionality
  const handleSearch = (key: string) => {
    if (!key || !key.trim()) {
      setFilteredAgentList(publishedAgentList);
    } else {
      const filteredSearchData = publishedAgentList?.filter((agent: any) =>
        agent?.name?.toLowerCase()?.includes(key?.toLowerCase())
      );
      setFilteredAgentList(filteredSearchData);
    }
  };

  // Effect to handle search when searchText prop changes
  useEffect(() => {
    if (searchText !== undefined) {
      handleSearch(searchText);
    }
  }, [searchText, publishedAgentList]);

  // Separate function to fetch agents - can be called from multiple places
  const fetchAgents = async () => {
    setLoading(true);
    try {
      const agents = await getAgent("pending,rejected,approved");
      setPublishedAgentList(agents);
      // Also update the filtered list to show the data
      setFilteredAgentList(agents);
    } catch (error) {
      console.error("Error fetching agents:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    // Call getAgent API when the component mounts
    fetchAgents();
  }, []);

  function formatDate(dateString: string) {
    const date = new Date(dateString);

    const day = String(date.getDate()).padStart(2, "0");
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const year = date.getFullYear();

    let hours = date.getHours();
    const minutes = String(date.getMinutes()).padStart(2, "0");
    const ampm = hours >= 12 ? "PM" : "AM";

    hours = hours % 12;
    hours = hours ? hours : 12;

    return `${day}-${month}-${year} | ${hours}:${minutes} ${ampm}`;
  }

  const truncateText = (text: string, maxLength = 100) => {
    return text.length > maxLength ? text.slice(0, maxLength) + "..." : text;
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "approved":
        return <Badge className="bg-green-500 hover:bg-green-600 p-1 rounded-lg">Approved</Badge>;
      case "rejected":
        return <Badge className="bg-red-500 hover:bg-red-600 p-1 rounded-lg">Rejected</Badge>;
      case "pending":
        return <Badge className="bg-amber-500 hover:bg-amber-600 p-1 rounded-lg">Under Review</Badge>;
      default:
        return <Badge>Unknown</Badge>;
    }
  };

  const handleViewDetails = (agent: any) => {
    setSelectedAgent(agent);
    setIsDetailOpen(true);
  };
  const handleNav = (agent: any, name: string, field: any, inputName: any, title: any, placeholder: any) => {
    const agentWithType = {
      ...agent,
      agent_type: "custom"
    };
    sessionStorage.setItem("field_type", field);
    sessionStorage.setItem("inputName", inputName);
    sessionStorage.setItem("placeholder", placeholder);
    sessionStorage.setItem("title", title);
    sessionStorage.setItem("agent", JSON.stringify(agentWithType));
    router.push(`/agent/${name}`);
  };
  const raiseRequest = async (comments: string) => {
    try {
      const payload = {
        status_from: selectedAgent?.status || "inactive",
        status_to: "pending",
        comments: comments
      };

      const response = await publishAgent(selectedAgent?.id, payload);

      if (response.ok) {
        // Update API status to refresh the list

        toast({
          title: "Agent Submitted for Review",
          description: "Your agent has been submitted for review.",
          variant: "success",
          duration: 2000
        });
      } else {
        toast({
          title: "Submission Failed",
          description: "There was an error submitting the agent for Review.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Submission Failed",
        description: "An unexpected error occurred while reviewing the agent.",
        variant: "destructive",
        duration: 2000
      });
      console.error("Error reviewing agent:", error);
    }
  };

  const handleEdit = async (agent: any) => {
    try {
      // Make API call to change status back to inactive
      const payload = {
        status_from: agent?.status || "rejected",
        status_to: "inactive",
        comments: "Agent moved back to draft for editing"
      };

      const response = await publishAgent(agent?.id, payload);

      if (response.ok) {
        // Close any open dialogs
        setIsDetailOpen(false);
        setSelectedAgent(null);

        // Refresh the data by calling the API again
        await fetchAgents();

        // Notify parent component to refresh My Agents tab
        if (onAgentMoved) {
          onAgentMoved();
        }

        toast({
          title: "Agent Moved to My Agents",
          description: `${agent.name} has been moved back to My Agents. You can now edit and republish it.`,
          variant: "success",
          duration: 3000
        });
      } else {
        toast({
          title: "Action Failed",
          description: "There was an error moving the agent back to My Agents.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Action Failed",
        description: "An unexpected error occurred while moving the agent back to My Agents.",
        variant: "destructive",
        duration: 2000
      });
      console.error("Error moving agent to My Agents:", error);
    }
  };

  return (
    <div>
      {" "}
      {loading ? (
        <TableSkeletonLoader />
      ) : filteredAgentList.length === 0 ? (
        <div className="w-full flex flex-col items-center justify-center py-10">
          <div className="text-4xl text-gray-400 mb-2">🔍</div>
          <h3 className="text-xl font-semibold text-gray-600 dark:text-gray-400">No agents found</h3>
          <p className="text-gray-500 dark:text-gray-500 mt-1">
            {searchText ? "Try adjusting your search" : "No published agents are available"}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 w-full">
          {filteredAgentList?.map((agent: any, index: number) => (
            <Card
              key={index}
              className="flex flex-col h-full shadow-md rounded-xl border-2 bg-gradient-to-br from-transparent via-transparent to-primary/25 relative overflow-hidden"
            >
              <CardHeader className="flex flex-row justify-between items-start gap-3 pb-2">
                <div className="flex items-center space-x-2">
                  <div className="bg-primary-foreground p-2 rounded-full overflow-hidden">
                    {agent?.image_url ? (
                      <img src={agent.image_url} alt={agent.name} className="w-8 h-8 rounded-full object-cover" />
                    ) : (
                      <AgenBuilderIcon className="w-8 h-8" />
                    )}
                  </div>
                  <CardTitle className="text-lg font-bold">{agent?.name}</CardTitle>
                </div>
                <Popover>
                  <PopoverTrigger asChild onClick={() => setSelectedAgent(agent)}>
                    <DotsHorizontalIcon className="w-6 h-6 cursor-pointer" />
                  </PopoverTrigger>
                  <PopoverContent align="start" side="left" className="w-50">
                    <ul>
                      <li
                        className="flex items-center space-x-2 cursor-pointer transition-all hover:bg-accent p-1"
                        onClick={() => handleViewDetails(agent)}
                      >
                        <MessageCircleQuestionIcon className="w-6 h-6" />
                        <span className="text-md font-semibold">View Details</span>
                      </li>
                      <li
                        className="flex items-center space-x-2 cursor-pointer transition-all hover:bg-accent p-1"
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
                        <span className="text-md font-semibold">Try Me</span>
                      </li>
                    </ul>
                  </PopoverContent>
                </Popover>
              </CardHeader>
              <CardContent className="flex flex-col flex-1">
                <ScrollArea className="h-20 mb-2">
                  <CardDescription className="leading-5">{truncateText(agent?.description)}</CardDescription>
                </ScrollArea>
                <div className="flex justify-between ">
                  <div>{agent && getStatusBadge(agent.status)}</div>
                  <div className=" text-xs text-gray-500 text-right">Created: {formatDate(agent.created_on)}</div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}{" "}
      {/* Agent Details Dialog using the new component */}
      <AgentDetailDialog
        isOpen={isDetailOpen}
        onOpenChange={setIsDetailOpen}
        selectedAgent={selectedAgent}
        handleEdit={handleEdit}
        formatDate={formatDate}
        // onRaiseRequest={() => {
        //   setIsDetailOpen(false);
        //   setIsSubmitCommentOpen(true);
        // }}
      />
      {/* Comment Dialog for Raise Request */}
      <Dialog open={isSubmitCommentOpen} onOpenChange={setIsSubmitCommentOpen}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle>Raise Request</DialogTitle>
            <DialogDescription>Submit your request regarding this agent.</DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <Textarea
              placeholder="Describe your request here..."
              className="min-h-[100px]"
              value={commentText}
              onChange={(e) => setCommentText(e.target.value)}
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setIsSubmitCommentOpen(false)}>
              Cancel
            </Button>
            <Button
              className="bg-primary hover:bg-primary/90"
              onClick={() => {
                raiseRequest(commentText);
                setIsSubmitCommentOpen(false);
                setCommentText("");
              }}
            >
              Submit Request
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
