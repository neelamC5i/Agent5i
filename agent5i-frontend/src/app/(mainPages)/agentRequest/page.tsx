"use client";
import React, { useState, useEffect } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Input } from "@/components/ui/input";
import { SearchIcon, RefreshCw } from "lucide-react";
import AgentRequestList from "./components/agentRequestList";
import { getAgentRequest } from "@/app/services/agentbuilder";
import { Button } from "@/components/ui/button";

export default function AgentRequestPage() {
  const [searchText, setSearchText] = useState("");
  const [activeTab, setActiveTab] = useState("pending");
  const [isLoading, setIsLoading] = useState(true);
  const [agentRequests, setAgentRequests] = useState<any[]>([]);
  useEffect(() => {
    // Fetch agent requests when component mounts or tab changes
    fetchAgentRequests(activeTab);
  }, [activeTab]);

  // Function to refresh data - can be called after approvals/rejections
  const refreshData = () => {
    fetchAgentRequests(activeTab);
  };

  const fetchAgentRequests = async (status: string) => {
    setIsLoading(true);
    try {
      // Using the existing getAgent function with the status filter
      const agents = await getAgentRequest(status);
      setAgentRequests(agents);
    } catch (error) {
      console.error("Error fetching agent requests:", error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSearch = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchText(e.target.value);
  };
  return (
    <div className="container mx-auto p-4 space-y-6">
      <div>
        <h1 className="text-2xl font-bold mb-2">Agent Approval Requests</h1>
        <p className="text-muted-foreground">Review and manage agent approval requests</p>
      </div>

      <div className="mt-6">
        <Tabs defaultValue="pending" value={activeTab} onValueChange={setActiveTab} className="w-full">
          <div className="flex items-center justify-between mb-4">
            <TabsList className="inline-flex h-10">
              <TabsTrigger
                value="pending"
                className="data-[state=active]:bg-primary data-[state=active]:text-primary-foreground"
              >
                Pending
              </TabsTrigger>
              <TabsTrigger value="approved" className="data-[state=active]:bg-green-500 data-[state=active]:text-white">
                Approved
              </TabsTrigger>
              <TabsTrigger value="rejected" className="data-[state=active]:bg-red-500 data-[state=active]:text-white">
                Rejected
              </TabsTrigger>
            </TabsList>

            <div className="flex items-center gap-2">
              <div className="relative w-64">
                <SearchIcon className="absolute left-2 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Search agents..."
                  className="pl-8 w-full"
                  value={searchText}
                  onChange={handleSearch}
                />
              </div>
              <Button
                size="icon"
                variant="outline"
                onClick={refreshData}
                disabled={isLoading}
                className="flex-shrink-0"
              >
                <RefreshCw className={`h-4 w-4 ${isLoading ? "animate-spin" : ""}`} />
              </Button>
            </div>
          </div>

          <TabsContent value="pending">
            <AgentRequestList
              searchText={searchText}
              agents={agentRequests}
              status="pending"
              isLoading={isLoading}
              onRefresh={refreshData}
            />
          </TabsContent>
          <TabsContent value="approved">
            <AgentRequestList
              searchText={searchText}
              agents={agentRequests}
              status="approved"
              isLoading={isLoading}
              onRefresh={refreshData}
            />
          </TabsContent>
          <TabsContent value="rejected">
            <AgentRequestList
              searchText={searchText}
              agents={agentRequests}
              status="rejected"
              isLoading={isLoading}
              onRefresh={refreshData}
            />
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
