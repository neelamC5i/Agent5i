"use client";
import { Button } from "@/components/ui/button";
import React, { useEffect, useState, useRef } from "react";
import { getDashboard } from "@/app/services/dashboard";
import AgentHub from "@/public/AgentHub.png";
import { useRouter } from "next/navigation";
// import { Grid2X2, ListIcon } from "lucide-react";
// import { ImagesSlider } from "@/components/ui/images-slider";

import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import CardSkeltetonLoader from "@/components/StaticComponent/cardLoader";
import { PlaceholdersAndVanishInput } from "@/components/ui/placeholders-and-vanish-input";
import { Cross1Icon } from "@radix-ui/react-icons";
// import AutocadDwgProcessingAgent from "@/components/agents/AutocadDwgProcessingAgent";
import ImageWithFallback from "@/components/ImageWithFallback";

// import Card from shadcn
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";

// Types for agent groups
interface AgentGroup {
  label: string;
  description: string;
  agents: any[];
}

const placeholders = [
  "Search...",
  "Crawler agent?",
  "Email tool?",
  "DB connect tool?",
  "Data analysis tool?",
  "Researcher Agent?"
];

const Page = () => {
  const router = useRouter();
  const [agentGroups, setAgentGroups] = useState<AgentGroup[]>([]);
  const [allAgents, setAllAgents] = useState<any[]>([]);
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [filteredAgents, setFilteredAgents] = useState<any[]>([]);
  const [isSearchResult, setIsSearchResult] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<string>("");
  // const [dwgDialog, setDwgDialog] = useState(false);
  // Add a new ref to access the PlaceholdersAndVanishInput's value
  const inputRef = useRef<any>(null);

  useEffect(() => {
    setIsLoading(true);
    getDashboard()
      .then((response) => {
        if (Array.isArray(response)) {
          // Filter out empty categories
          const nonEmptyGroups = response.filter(group => group.agents && group.agents.length > 0);
          setAgentGroups(nonEmptyGroups);
          
          // Also maintain flattened agents for search
          const agents = nonEmptyGroups.flatMap((agentGrp) => agentGrp?.agents || []);
          setAllAgents(agents);
          setFilteredAgents(agents);
          
          // Set first non-empty tab as active
          if (nonEmptyGroups.length > 0) {
            setActiveTab(nonEmptyGroups[0].label);
          }
          // cookieUtils.setJSON("agentData", response);
        } else {
          console.error("Unexpected response format: ", response);
        }
      })
      .catch((error) => {
        console.error("Error fetching dashboard data: ", error);
      })
      .finally(() => setIsLoading(false));
  }, []);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchQuery(e.target.value);
  };

  const clearSearch = () => {
    setSearchQuery("");
    setIsSearchResult(false);
    setFilteredAgents(allAgents);
    // Force the input component to reset its value
    if (inputRef.current) {
      inputRef.current.resetValue();
    }
  };

  const onSearch = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (searchQuery.trim() === "") {
      setFilteredAgents(allAgents);
      setIsSearchResult(false);
    } else {
      const filtered = allAgents.filter((agent) => 
        agent.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        agent.description.toLowerCase().includes(searchQuery.toLowerCase())
      );
      setFilteredAgents(filtered);
      setIsSearchResult(true);
    }
  };



  // Find agent counts for each tab
  const getAgentCount = (groupLabel: string) => {
    const group = agentGroups.find(g => g.label === groupLabel);
    return group?.agents?.length || 0;
  };
  const handleNav = (agent: any, name: string, field: any, inputName: any, title: any, placeholder: any) => {
    // setOpen(true);
    sessionStorage.setItem("field_type", field);
    sessionStorage.setItem("inputName", inputName);
    sessionStorage.setItem("placeholder", placeholder);
    sessionStorage.setItem("title", title);
    sessionStorage.setItem("agent", JSON.stringify(agent));
    router.push(`/agent/${name}`);
  };

  return (
    <div>
      <div className="flex justify-between pr-2 pb-2 p-2 items-center">
        <div className="text-primary font-bold text-md">Library</div>
        <div className="w-[35%]">
          <PlaceholdersAndVanishInput 
            ref={inputRef}
            placeholders={placeholders} 
            onChange={handleChange} 
            onSubmit={onSearch}
            value={searchQuery} 
          />
        </div>
        <div className="flex justify-between gap-2 pr-8 items-center">
          {/* <ListIcon width="28" height="28" />
          <Grid2X2 width="28" height="28" /> */}
        </div>
      </div>
      <Separator />
      <div className="mt-4 pr-8 pl-2">
        {isSearchResult && (
          <div className="mb-4">
            <Button variant="link" className="p-2 gap-2">
              Search: &quot;{searchQuery}&quot; ({filteredAgents.length} results)
              <Cross1Icon
                color="red"
                onClick={clearSearch}
                className="cursor-pointer"
              />
            </Button>
          </div>
        )}
        
        {isLoading ? (
          <CardSkeltetonLoader />
        ) : isSearchResult ? (
          // Show search results without tabs
          filteredAgents.length > 0 ? (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-2 w-full">
              {filteredAgents.map((agent, index) => {
                return renderAgentCard(agent, index);
              })}
            </div>
          ) : (
            <p className="text-center text-gray-500 text-lg mt-6">No agents found matching &quot;{searchQuery}&quot;</p>
          )
        ) : (
          // Show tabbed interface
          <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
            <TabsList className="grid grid-cols-3 lg:grid-cols-6 w-full mb-6">
              {agentGroups.map((group) => (
                <TabsTrigger 
                  key={group.label} 
                  value={group.label}
                  className="text-xs lg:text-sm font-medium"
                >
                  <span className="truncate">{group.label} ({getAgentCount(group.label)})</span>
                </TabsTrigger>
              ))}
            </TabsList>
            
            {agentGroups.map((group) => (
              <TabsContent key={group.label} value={group.label} className="mt-0">
                {group.description && (
                  <div className="mb-4 p-4 bg-muted/20 rounded-lg">
                    <p className="text-sm text-muted-foreground">{group.description}</p>
                  </div>
                )}
                {group.agents.length > 0 ? (
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-2 w-full">
                    {group.agents.map((agent, index) => {
                      return renderAgentCard(agent, index);
                    })}
                  </div>
                ) : (
                  <div className="text-center py-12">
                    <p className="text-gray-500 text-lg">No agents in this category yet</p>
                    <p className="text-sm text-muted-foreground mt-2">Check back later for new agents!</p>
                  </div>
                )}
              </TabsContent>
            ))}
          </Tabs>
        )}
      </div>
    </div>
  );

  // Helper function to render agent cards
  function renderAgentCard(agent: any, index: number) {
    const imageUrl =
      agent && typeof agent.image_url === "string" && agent.image_url.trim().length > 0
        ? agent.image_url
        : AgentHub.src;

    return (
      <Card
        key={`${agent.name}-${index}`}
        className="flex flex-col h-full shadow-md rounded-xl border-2 bg-gradient-to-br from-transparent via-transparent to-primary/25 relative overflow-hidden"
      >
        <CardHeader className="flex flex-row justify-between items-start gap-3 pb-2">
          <div className="relative">
            <div className="absolute inset-0 w-12 h-12 rounded-xl blur-md " />
            <ImageWithFallback
              src={imageUrl}
              alt={agent.name}
              className="w-12 h-12 object-cover rounded-xl border relative z-10"
              style={{ objectFit: "cover" }}
              loading="lazy"
              referrerPolicy="no-referrer"
            />
          </div>
          <Button
            variant="outline"
            className="flex-wrap w-20 text-primary font-semibold py-2 rounded-xl"
            onClick={() =>
              handleNav(
                agent,
                agent.name,
                agent.input_params.map((input: any) => input.field_type),
                agent.input_params.map((input: any) => input.name),
                agent.input_params.map((input: any) => input.title),
                agent.input_params.map((input: any) => input.placeholder)
              )
            }
          >
            Try Me
          </Button>
        </CardHeader>
        <CardContent className="flex flex-col flex-1">
          <div className="flex-1">
            <CardTitle className="text-lg font-bold ">
              {agent.name.replace(/([a-z])([A-Z])/g, "$1 $2")}
            </CardTitle>
          </div>
          <ScrollArea className="h-24 mb-2">
            <CardDescription className="leading-5">{agent.description}</CardDescription>
          </ScrollArea>
          <div className="mt-auto text-center"></div>
        </CardContent>
      </Card>
    );
  }
};

export default Page;
