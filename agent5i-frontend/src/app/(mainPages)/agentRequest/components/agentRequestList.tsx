import React, { useState, useEffect } from "react";
import { DotsHorizontalIcon } from "@radix-ui/react-icons";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import AgenBuilderIcon from "@/components/icons/agentBuilderIcon";
import TableSkeletonLoader from "@/components/StaticComponent/tableLoader";
import AgentDetailDialog from "./AgentDetailDialogNew";
import { useRouter } from "next/navigation";
import { MessageCircleQuestionIcon } from "lucide-react";

interface AgentRequestListProps {
  agents: any[];
  status: string;
  searchText: string;
  isLoading: boolean;
  onRefresh?: () => void;
}

export default function AgentRequestList({ agents, status, searchText, isLoading, onRefresh }: AgentRequestListProps) {
  const [filteredAgents, setFilteredAgents] = useState<any[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<any>(null);
  const [isDetailOpen, setIsDetailOpen] = useState(false);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const router = useRouter();

  useEffect(() => {
    // Filter agents based on search text
    if (searchText.trim() === "") {
      setFilteredAgents(agents);
    } else {
      const filtered = agents.filter((agent) => agent.name?.toLowerCase().includes(searchText.toLowerCase()));
      setFilteredAgents(filtered);
    }
  }, [agents, searchText]);

  // Add a new useEffect to refresh the selected agent details when refreshTrigger changes
  useEffect(() => {
    if (refreshTrigger > 0 && selectedAgent) {
      // Find the updated agent data from the agents array
      const updatedAgent = agents.find((agent) => agent.id === selectedAgent.id);
      if (updatedAgent) {
        setSelectedAgent(updatedAgent);
      }
      // Note: Removed onRefresh() call to prevent infinite loop
    }
  }, [refreshTrigger, agents, selectedAgent]);

  const formatDate = (dateString: string) => {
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
  };

  const truncateText = (text: string, maxLength = 100) => {
    if (!text) return "";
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
    // Reset refreshTrigger when opening a new agent detail to maintain consistency
    setRefreshTrigger(0);
  };

  if (isLoading) {
    return <TableSkeletonLoader />;
  }

  if (filteredAgents.length === 0) {
    return (
      <div className="w-full flex flex-col items-center justify-center py-10">
        <div className="text-4xl text-gray-400 mb-2">🔍</div>
        <h3 className="text-xl font-semibold text-gray-600 dark:text-gray-400">No agent requests found</h3>
        <p className="text-gray-500 dark:text-gray-500 mt-1">
          {searchText ? "Try adjusting your search" : `No ${status} agent requests available`}
        </p>
      </div>
    );
  }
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

  return (
    <div>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 w-full">
        {filteredAgents.map((agent, index) => (
          <Card
            key={index}
            className={`flex flex-col h-full shadow-md rounded-xl border-2 relative overflow-hidden transition-all duration-300 hover:shadow-lg ${
              status === "pending"
                ? "bg-gradient-to-br from-transparent via-transparent to-primary/25"
                : status === "approved"
                ? "bg-gradient-to-br from-transparent via-transparent to-green-500/20"
                : "bg-gradient-to-br from-transparent via-transparent to-red-500/20"
            }`}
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
                <CardTitle className="text-lg font-bold">{agent.name}</CardTitle>
              </div>{" "}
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
                      onClick={() => {
                        // Use the agent from the current scope to ensure we have the latest data
                        handleNav(
                          agent,
                          agent.name,
                          agent.input_params.map((input: any) => input.field_type),
                          agent.input_params.map((input: any) => input.name),
                          agent.input_params.map((input: any) => input.title),
                          agent.input_params.map((input: any) => input.placeholder)
                        );
                      }}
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
                <CardDescription className="leading-5">{truncateText(agent.description)}</CardDescription>
              </ScrollArea>{" "}
              <div className="flex flex-col gap-2 mt-1">
                <div className="flex justify-between items-center">
                  <div>{getStatusBadge(agent.status || status)}</div>
                  <div className="text-xs text-gray-500 text-right">Created: {formatDate(agent.created_on)}</div>
                </div>

                <div className="flex justify-between text-xs text-muted-foreground mt-1 pt-1 border-t border-dashed border-gray-200">
                  <div>ID: {agent.id}</div>
                  <div>Created by: User #{agent.created_by}</div>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>{" "}
      {selectedAgent && (
        <AgentDetailDialog
          isOpen={isDetailOpen}
          onOpenChange={setIsDetailOpen}
          selectedAgent={selectedAgent}
          formatDate={formatDate}
          onActionComplete={() => {
            // Call parent refresh function to fetch updated data
            if (onRefresh) {
              onRefresh();
            }
            // After parent refreshes, update the local state
            setRefreshTrigger((prev) => prev + 1);
          }}
        />
      )}
    </div>
  );
}
