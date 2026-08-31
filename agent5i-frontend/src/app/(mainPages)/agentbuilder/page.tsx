"use client";
import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import AgenBuilderIcon from "@/components/icons/agentBuilderIcon";
import CreateAgentDialog from "./createAgentDialog";
import { getAgent } from "@/app/services/agentbuilder";
import { DotsHorizontalIcon, PlusIcon } from "@radix-ui/react-icons";
import AgentAction from "./agentAction";
import TableSkeletonLoader from "@/components/StaticComponent/tableLoader";
import AgentSelectionDialog from "./AgentSelectionDialog";
import { cookieUtils } from "@/lib/cookieUtils";
// import Card from shadcn
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import PublishedAgents from "./publishedAgents";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { getDashboard } from "@/app/services/dashboard";
import { useRouter } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import {  Crown, User, Calendar, Edit, Trash2 } from "lucide-react";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { AgentPattern, PatternType } from "../pattern/types";
import { patternService } from "../../services/templates";
import PatternDropdown from "../pattern/components/PatternDropdown";
import { useToast } from "@/hooks/use-toast";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";

export default function AgentsPage() {
  const { toast } = useToast();
  const [isOpen, setIsOpen] = useState(false);
  const [agentList, setAgentList] = useState<any>([]);
  const [loading, setLoading] = useState(false);
  const [apiStatus, setApiStatus] = useState(false);
  const [selectedAgent, setSelectedAgent] = useState<any>(null);
  const [isEdit, setIsEdit] = useState(false);
  const [openAgentSelection, setOpenAgentSelection] = useState(false);
  const [parsedData, setParsedData] = useState<any>();
  const [filteredAgentList, setFilteredAgentList] = useState<any>([]);
  const [searchText, setSearchText] = useState<string>();
  const [agentsData, setAgentsData] = useState<any[]>([]);
  const router = useRouter();
  
  // Pattern state
  const [activeTab, setActiveTab] = useState("my-agents");
  const [patterns, setPatterns] = useState<AgentPattern[]>([]);
  const [filteredPatterns, setFilteredPatterns] = useState<AgentPattern[]>([]);
  const [patternSearchText, setPatternSearchText] = useState("");
  const [isPatternLoading, setIsPatternLoading] = useState(true);
  const [patternError, setPatternError] = useState<string | null>(null);
  
  // Confirmation dialog state
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [patternToDelete, setPatternToDelete] = useState<AgentPattern | null>(null);
  const [openDropdownId, setOpenDropdownId] = useState< number | null | undefined>(null);
  const [patternCurrentPage, setPatternCurrentPage] = useState(1);
  const patternRowsPerPage = 9;
  const patternTotalPages = Math.ceil(filteredPatterns.length / patternRowsPerPage);
  const paginatedPatterns = filteredPatterns.slice(
    (patternCurrentPage - 1) * patternRowsPerPage,
    patternCurrentPage * patternRowsPerPage
  );
  const handleSearch = (key: string) => {
    if (!key || !key.trim()) {
      setFilteredAgentList(agentList);
    } else {
      const filteredSearchData = agentList?.filter(
        (agent: any) => agent?.name?.toLowerCase()?.includes(key?.toLowerCase()) || false
      );
      setFilteredAgentList(filteredSearchData);
    }
  };
  // const [editableData, setEditableData] = useState();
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

  useEffect(() => {
    setLoading(true);
    getAgent("inactive")
      .then((response) => {
        if (Array.isArray(response)) {
          setLoading(false);
          setApiStatus(true);
          setAgentList(response);
          setFilteredAgentList(response);
        } else {
          setLoading(false);
          setAgentList([]);
        }
      })
      .catch((error) => {
        console.error("Error fetching Agenta:", error);
        setAgentList([]);
      });
  }, [apiStatus]);


  useEffect(() => {
    const fetchAgents = async () => {
      try {
        const response = await getDashboard();
        if (Array.isArray(response)) {
          setAgentsData(response);
        } else {
          setAgentsData([]);
          console.log(agentsData);

        }

      } catch (error) {
        console.error("Error fetching Agents:", error);
        setAgentsData([]);
      }
    };

    fetchAgents();
  }, []);
  
  // Pattern effects
  useEffect(() => {
    const fetchPatterns = async () => {
      try {
        setIsPatternLoading(true);
        setPatternError(null);
        const fetchedPatterns = await patternService.getPatterns();
        setPatterns(fetchedPatterns);
        setFilteredPatterns(fetchedPatterns);
      } catch (err) {
        setPatternError(err instanceof Error ? err.message : "Failed to fetch patterns");
      } finally {
        setIsPatternLoading(false);
      }
    };
    fetchPatterns();
  }, []);
  
  useEffect(() => {
    const filtered = patterns.filter(
      (pattern) =>
        pattern.name.toLowerCase().includes(patternSearchText.toLowerCase()) ||
        pattern.description.toLowerCase().includes(patternSearchText.toLowerCase())
    );
    setFilteredPatterns(filtered);
    setPatternCurrentPage(1);
  }, [patternSearchText, patterns]);
  const truncateText = (text: string, maxLength = 100) => {
    return text.length > maxLength ? text.slice(0, maxLength) + "..." : text;
  };
  
  // Pattern handlers
  const handlePatternSelection = (patternType: PatternType) => {
    // Navigate to pattern builder with pattern type
    router.push(`/pattern/builder?type=${patternType}`);
  };
  
  const handleEditPattern = (pattern: AgentPattern) => {
    // Determine pattern type from pattern_type or agent_type
    let type = pattern.pattern_type;
    if (!type && pattern.agent_type) {
      if (pattern.agent_type === 'custom-sequential') {
        type = 'sequential';
      } else if (pattern.agent_type === 'custom-supervisor') {
        type = 'supervisor';
      }
    }
    
    const url = type ? `/pattern/builder?id=${pattern.id}&type=${type}` : `/pattern/builder?id=${pattern.id}`;
    router.push(url);
  };
  
  const handleDeletePattern = (pattern: AgentPattern) => {
    setPatternToDelete(pattern);
    setOpenDropdownId(null); // Close dropdown
    setShowDeleteConfirm(true);
  };

  const confirmDeletePattern = async () => {
    if (!patternToDelete) return;
    
    try {
      // Determine pattern type from pattern_type or agent_type
      let patternType = patternToDelete.pattern_type;
      if (!patternType && patternToDelete.agent_type) {
        if (patternToDelete.agent_type === 'custom-sequential') {
          patternType = 'sequential';
        } else if (patternToDelete.agent_type === 'custom-supervisor') {
          patternType = 'supervisor';
        }
      }
      
      await patternService.deletePattern(patternToDelete.id, patternType);
      const updatedPatterns = patterns.filter(t => t.id !== patternToDelete.id);
      setPatterns(updatedPatterns);
      setFilteredPatterns(updatedPatterns.filter(t => 
        t.name.toLowerCase().includes(patternSearchText.toLowerCase()) ||
        t.description.toLowerCase().includes(patternSearchText.toLowerCase())
      ));
      toast({
        title: "Success",
        description: "Pattern deleted successfully.",
        duration: 2000
      });
    } catch (err) {
      toast({
        title: "Error",
        description: "Failed to delete pattern. Please try again.",
        variant: "destructive",
        duration: 3000
      });
    } finally {
      // Ensure proper cleanup
      setShowDeleteConfirm(false);
      setPatternToDelete(null);
      setOpenDropdownId(null);
      // Force a brief delay to allow modal cleanup
      setTimeout(() => {
        document.body.style.pointerEvents = '';
      }, 100);
    }
  };

  const handleTryPattern = (pattern: AgentPattern) => {
    // Determine pattern type from pattern_type or agent_type
    let patternType = pattern.pattern_type;
    if (!patternType && pattern.agent_type) {
      if (pattern.agent_type === 'custom-sequential') {
        patternType = 'sequential';
      } else if (pattern.agent_type === 'custom-supervisor') {
        patternType = 'supervisor';
      }
    }
    patternType = patternType || 'supervisor';

    const supervisorSkills =
      pattern.supervisor_config && 'skills' in pattern.supervisor_config
        ? pattern.supervisor_config.skills || []
        : [];
    
    // Convert pattern to agent-like structure for the agent test page
    const patternAsAgent = {
      name: pattern.name,
      description: pattern.description,
      agent_type: pattern.agent_type || (patternType === 'sequential' ? 'custom-sequential' : 'custom-supervisor'),
      supervisor_config: pattern.supervisor_config,
      workers_config: pattern.workers_config,
      nodes_config: pattern.nodes_config, // Add nodes_config for sequential patterns
      max_iterations: pattern.max_iterations,
      logging_config: pattern.logging_config,
      pattern_type: patternType, // Ensure pattern_type is included
      // Extract MCP tools from pattern configuration
      mcp_tools: pattern.supervisor_config?.mcp_tools 
        || pattern.workers_config?.flatMap(w => w.mcp_tools || []) 
        || pattern.nodes_config?.flatMap(n => n.mcp_tools || []) 
        || [],
      use_mcp_tools: pattern.supervisor_config?.use_mcp_tools 
        || pattern.workers_config?.some(w => w.use_mcp_tools) 
        || pattern.nodes_config?.some(n => n.use_mcp_tools) 
        || false,
      skills: supervisorSkills
        || pattern.workers_config?.flatMap(w => w.skills || []) 
        || pattern.nodes_config?.flatMap(n => n.skills || []) 
        || [],
      input_params: [
        {
          name: "user_input",
          title: "User Input",
          placeholder: "Enter your request or query...",
          field_type: "text",
          input: ""
        }
      ]
    };

    // Add pattern-specific input parameters
    if (patternType === 'sequential') {
      // For sequential patterns, add step-specific controls if needed
      patternAsAgent.input_params.push({
        name: "sequence_input",
        title: "Sequence Input",
        placeholder: "Input for the sequential process...",
        field_type: "textarea",
        input: ""
      });
      
      // Add temperature control for sequential nodes
      if (pattern.nodes_config && pattern.nodes_config.length > 0) {
        patternAsAgent.input_params.push({
          name: "sequential_temperature",
          title: "Sequential Temperature",
          placeholder: "Temperature for sequential steps",
          field_type: "slider",
          input: String(pattern.nodes_config[0]?.temperature || 0.7)
        });
      }
    } else {
      // For supervisor patterns, add traditional controls
      patternAsAgent.input_params.push({
        name: "max_iterations",
        title: "Max Iterations",
        placeholder: "Maximum number of iterations",
        field_type: "slider",
        input: String(pattern.max_iterations || 15)
      });

      // Add temperature controls if supervisor exists
      if (pattern.supervisor_config) {
        patternAsAgent.input_params.push({
          name: "supervisor_temperature",
          title: "Supervisor Temperature",
          placeholder: "Temperature for supervisor",
          field_type: "slider",
          input: String(pattern.supervisor_config.temperature || 0.7)
        });
      }

      // Add worker temperature if workers exist
      if (pattern.workers_config && pattern.workers_config.length > 0) {
        patternAsAgent.input_params.push({
          name: "worker_temperature",
          title: "Worker Temperature",
          placeholder: "Temperature for workers",
          field_type: "slider",
          input: String(pattern.workers_config[0]?.temperature || 0.7)
        });
      }
    }

    // Set session storage for agent page
    sessionStorage.setItem("agent", JSON.stringify(patternAsAgent));
    sessionStorage.setItem("field_type", JSON.stringify(patternAsAgent.input_params.map(p => p.field_type)));
    sessionStorage.setItem("inputName", JSON.stringify(patternAsAgent.input_params.map(p => p.name)));
    sessionStorage.setItem("title", JSON.stringify(patternAsAgent.input_params.map(p => p.title)));
    sessionStorage.setItem("placeholder", JSON.stringify(patternAsAgent.input_params.map(p => p.placeholder)));
    
    // Navigate to agent test page
    router.push(`/agent/${encodeURIComponent(pattern.name)}`);
  };
  
  const getPatternTypeDisplay = (pattern: AgentPattern) => {
    let patternType = pattern.pattern_type;
    if (!patternType && pattern.agent_type) {
      if (pattern.agent_type === 'custom-sequential') {
        patternType = 'sequential';
      } else if (pattern.agent_type === 'custom-supervisor') {
        patternType = 'supervisor';
      }
    }
    return patternType || 'supervisor';
  };
  
  const getPatternTypeColor = (patternType: string) => {
    switch (patternType) {
      case 'sequential':
        return 'bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200';
      case 'supervisor':
        return 'bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200';
      default:
        return 'bg-gray-100 text-gray-800 dark:bg-gray-900 dark:text-gray-200';
    }
  };
  
  const formatPatternDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric"
    });
  };
  
  const getStatusColor = (status: string) => {
    switch (status) {
      case "active":
        return "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200";
      case "inactive":
        return "bg-gray-100 text-gray-800 dark:bg-gray-900 dark:text-gray-200";
      case "draft":
        return "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200";
      default:
        return "bg-gray-100 text-gray-800 dark:bg-gray-900 dark:text-gray-200";
    }
  };
  const permissionList = cookieUtils.getJSON("permissions") || {};
  const canCreate = permissionList?.["customagent"].includes("add_customagent");
  // Function to handle tab change and clear search text
  const handleTabChange = () => {
    setSearchText("");
    setFilteredAgentList(agentList);
  };

  // Function to refresh My Agents data - can be called from PublishedAgents
  const refreshMyAgents = () => {
    setApiStatus(!apiStatus); // This will trigger the useEffect that fetches inactive agents
  };
  return (
    <div className="p-6">
      {" "}
      <div className="flex justify-between items-center mb-4">
        <h1 className="text-xl font-bold">SDK</h1>
      </div>
      <Tabs defaultValue="my-agents" className="w-full" onValueChange={setActiveTab}>
        <div className="flex items-center space-x-6 mb-6 bg-gradient-to-r from-gray-50 to-gray-100 dark:from-gray-900 dark:to-gray-800 p-2 rounded-2xl shadow-md border border-gray-100 dark:border-gray-800">
          <TabsList className="bg-white/90 dark:bg-gray-900/90 backdrop-blur-md rounded-xl shadow-lg border border-gray-200 dark:border-gray-700 p-1 overflow-hidden">
            <TabsTrigger
              value="my-agents"
              className="flex-1 px-8 py-3 rounded-lg data-[state=active]:bg-primary data-[state=active]:text-primary-foreground data-[state=active]:shadow-md transition-all duration-200 ease-in-out font-medium text-sm"
              onClick={handleTabChange}
            >
              My Agents
            </TabsTrigger>
            <TabsTrigger
              value="published"
              className="flex-1 px-8 py-3 rounded-lg data-[state=active]:bg-primary data-[state=active]:text-primary-foreground data-[state=active]:shadow-md transition-all duration-200 ease-in-out font-medium text-sm"
              onClick={handleTabChange}
            >
              Published Agents
            </TabsTrigger>
            <TabsTrigger
              value="patterns"
              className="flex-1 px-8 py-3 rounded-lg data-[state=active]:bg-primary data-[state=active]:text-primary-foreground data-[state=active]:shadow-md transition-all duration-200 ease-in-out font-medium text-sm"
              onClick={handleTabChange}
            >
              Patterns
            </TabsTrigger>
          </TabsList>{" "}
          <div className="flex-grow flex justify-center">
            <div className="relative w-full max-w-2xl">
              <input
                type="text"
                placeholder={activeTab === "patterns" ? "Search patterns..." : "Search agents..."}
                className="w-full bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-xl pl-12 pr-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary shadow-sm transition-all duration-200 text-sm"
                value={activeTab === "patterns" ? patternSearchText : searchText || ""}
                onChange={(e) => {
                  if (activeTab === "patterns") {
                    setPatternSearchText(e.target.value);
                  } else {
                    setSearchText(e.target.value);
                    handleSearch(e.target.value);
                  }
                }}
              />
              <svg
                xmlns="http://www.w3.org/2000/svg"
                className="h-5 w-5 absolute left-4 top-1/2 transform -translate-y-1/2 text-gray-400"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
                />
              </svg>
            </div>
          </div>
          {/* <Button
              className="bg-primary hover:bg-primary/90 text-primary-foreground gap-2 whitespace-nowrap py-3 px-6 rounded-xl shadow-lg border border-primary/20 transition-all duration-200"
              onClick={() => {
                router.push('/agentTemplate');
              }}
            >
              <PlusIcon className="h-5 w-5" />
              <span className="font-medium">Create Template</span>
            </Button> */}
          
          {/* Conditional action buttons based on active tab */}
          {activeTab === "patterns" ? (
            <PatternDropdown onPatternSelect={handlePatternSelection} />
          ) : (
            canCreate && (
              <Button
                className="bg-primary hover:bg-primary/90 text-primary-foreground gap-2 whitespace-nowrap py-3 px-6 rounded-xl shadow-lg border border-primary/20 transition-all duration-200"
                onClick={() => {
                  setOpenAgentSelection(true);
                }}
              >
                <PlusIcon className="h-5 w-5" />
                <span className="font-medium">Create Agent</span>
              </Button>
            )
          )}
        </div>
        <TabsContent value="my-agents">
          {loading ? (
            <TableSkeletonLoader />
          ) : filteredAgentList.length === 0 ? (
            <div className="w-full flex flex-col items-center justify-center py-10">
              <div className="text-4xl text-gray-400 mb-2">🔍</div>
              <h3 className="text-xl font-semibold text-gray-600 dark:text-gray-400">No agents found</h3>
              <p className="text-gray-500 dark:text-gray-500 mt-1">
                {searchText ? "Try adjusting your search" : "No agents are available"}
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
                        {agent.image_url ? (
                          <img src={agent.image_url} alt={agent.name} className="w-8 h-8 rounded-full object-cover" />
                        ) : (
                          <AgenBuilderIcon className="w-8 h-8" />
                        )}
                      </div>
                      <CardTitle className="text-lg font-bold">{agent.name}</CardTitle>
                    </div>
                    <Popover>
                      <PopoverTrigger asChild onClick={() => setSelectedAgent(agent)}>
                        <DotsHorizontalIcon className="w-6 h-6 cursor-pointer" />
                      </PopoverTrigger>
                      <PopoverContent align="start" side="left" className="w-50">
                        <AgentAction
                          selectedAgent={selectedAgent}
                          setApiStatus={setApiStatus}
                          setIsEdit={setIsEdit}
                          setParsedData={setParsedData}
                          setIsOpen={setIsOpen}
                          apiStatus={apiStatus}
                        />
                      </PopoverContent>
                    </Popover>
                  </CardHeader>
                  <CardContent className="flex flex-col flex-1">
                    <ScrollArea className="h-20 mb-2">
                      <CardDescription className="leading-5">{truncateText(agent.description)}</CardDescription>
                    </ScrollArea>
                    <div className="mt-2 text-xs text-gray-500 text-right">Created: {formatDate(agent.created_on)}</div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>{" "}
        <TabsContent value="published">
          <PublishedAgents searchText={searchText} onAgentMoved={refreshMyAgents} />
        </TabsContent>
        <TabsContent value="patterns">
          {isPatternLoading ? (
            <TableSkeletonLoader />
          ) : patternError ? (
            <div className="w-full flex flex-col items-center justify-center py-10">
              <div className="text-destructive mb-2">Failed to load patterns</div>
              <div className="text-sm text-muted-foreground mb-4">{patternError}</div>
              <Button onClick={() => window.location.reload()}>Retry</Button>
            </div>
          ) : filteredPatterns.length === 0 ? (
            <div className="w-full flex flex-col items-center justify-center py-10">
              <div className="text-4xl text-gray-400 mb-2">📋</div>
              <h3 className="text-xl font-semibold text-gray-600 dark:text-gray-400">No patterns found</h3>
              <p className="text-gray-500 dark:text-gray-500 mt-1">
                {patternSearchText ? "Try adjusting your search" : "No patterns are available"}
              </p>
            </div>
          ) : (
            <div>
              <ScrollArea>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 p-4">
                  {paginatedPatterns.map((pattern) => (
                    <Card
                      key={pattern.id}
                      className="flex flex-col h-full shadow-md rounded-xl border-2 bg-gradient-to-br from-transparent via-transparent to-primary/25 relative overflow-hidden hover:shadow-lg transition-shadow duration-200 cursor-pointer group"
                      // onClick={() => handleEditPattern(pattern.id!)}
                    >
                      <CardHeader className="pb-3">
                        <div className="flex items-start justify-between">
                          <div className="flex-1 min-w-0">
                            <CardTitle className="text-lg truncate">{pattern.name}</CardTitle>
                            <CardDescription className="mt-1 text-sm line-clamp-2">
                              {pattern.description}
                            </CardDescription>
                          </div>
                          <DropdownMenu 
                            open={openDropdownId === pattern.id} 
                            onOpenChange={(open) => setOpenDropdownId(open ? pattern.id : null)}
                          >
                            <DropdownMenuTrigger asChild onClick={(e) => e.stopPropagation()}>
                              <Button variant="ghost" className="h-8 w-8 p-0 opacity-0 group-hover:opacity-100 transition-opacity">
                                <span className="sr-only">Open menu</span>
                                <svg className="h-4 w-4" fill="currentColor" viewBox="0 0 20 20">
                                  <path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z" />
                                </svg>
                              </Button>
                            </DropdownMenuTrigger>
                            <DropdownMenuContent align="end" className="p-2">
                              <DropdownMenuItem onClick={(e) => {
                                e.stopPropagation();
                                handleTryPattern(pattern);
                              }}>
                                <AgenBuilderIcon className="mr-2 h-4 w-4" />
                                Try me
                              </DropdownMenuItem>
                              {/* <DropdownMenuSeparator /> */}
                              <DropdownMenuItem onClick={(e) => {
                                e.stopPropagation();
                                handleEditPattern(pattern);
                              }}>
                                <Edit className="mr-2 h-4 w-4" />
                                Edit
                              </DropdownMenuItem>
                              {/* <DropdownMenuSeparator /> */}
                              
                              <DropdownMenuItem
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleDeletePattern(pattern);
                                }}
                                className="text-destructive"
                              >
                                <Trash2 className="mr-2 h-4 w-4" />
                                Delete
                              </DropdownMenuItem>
                            </DropdownMenuContent>
                          </DropdownMenu>
                        </div>
                        <div className="flex items-center justify-between mt-3">
                          <div className="flex items-center gap-2">
                            <Badge className={getStatusColor(pattern.status)}>
                              {pattern.status}
                            </Badge>
                            <Badge variant="outline" className={getPatternTypeColor(getPatternTypeDisplay(pattern))}>
                              {getPatternTypeDisplay(pattern)}
                            </Badge>
                          </div>
                          <div className="flex items-center gap-2 text-sm text-muted-foreground">
                            <Calendar className="w-3 h-3" />
                            {formatPatternDate(pattern.updated_at || pattern.created_on!)}
                          </div>
                        </div>
                      </CardHeader>
                      <CardContent>
                        <div className="space-y-3">
                          <div className="flex items-center justify-between">
                            <TooltipProvider>
                              <div className="flex items-center gap-2">
                                {getPatternTypeDisplay(pattern) === 'sequential' ? (
                                  <Tooltip>
                                    <TooltipTrigger>
                                      <div className="flex items-center gap-1 text-sm text-muted-foreground">
                                        <svg className="w-4 h-4 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                                        </svg>
                                        <span>{pattern.nodes_config?.length || 0}</span>
                                      </div>
                                    </TooltipTrigger>
                                    <TooltipContent>
                                      <p>Sequential Steps</p>
                                    </TooltipContent>
                                  </Tooltip>
                                ) : (
                                  <>
                                    <Tooltip>
                                      <TooltipTrigger>
                                        <div className="flex items-center gap-1 text-sm text-muted-foreground">
                                          <Crown className="w-4 h-4 text-blue-600" />
                                          <span>1</span>
                                        </div>
                                      </TooltipTrigger>
                                      <TooltipContent>
                                        <p>Supervisor Agent</p>
                                      </TooltipContent>
                                    </Tooltip>
                                    <Tooltip>
                                      <TooltipTrigger>
                                        <div className="flex items-center gap-1 text-sm text-muted-foreground">
                                          <User className="w-4 h-4 text-green-600" />
                                          <span>{pattern.workers_config?.length || 0}</span>
                                        </div>
                                      </TooltipTrigger>
                                      <TooltipContent>
                                        <p>Worker Agents</p>
                                      </TooltipContent>
                                    </Tooltip>
                                  </>
                                )}
                              </div>
                            </TooltipProvider>
                            <div className="text-xs text-muted-foreground">
                              {getPatternTypeDisplay(pattern) === 'sequential' ? 'Sequential Pattern' : `Max: ${pattern.max_iterations} iterations`}
                            </div>
                          </div>
                          <div className="space-y-1">
                            <div className="text-xs font-medium text-muted-foreground">
                              {getPatternTypeDisplay(pattern) === 'sequential' ? 'Steps:' : 'Workers:'}
                            </div>
                            <div className="flex flex-wrap gap-1">
                              {getPatternTypeDisplay(pattern) === 'sequential' ? (
                                pattern.nodes_config && pattern.nodes_config.length > 0 ? (
                                  <>
                                    {pattern.nodes_config.slice(0, 3).map((node, index) => (
                                      <Badge key={index} variant="outline" className="text-xs">
                                        {node.name || `Step ${index + 1}`}
                                      </Badge>
                                    ))}
                                    {pattern.nodes_config.length > 3 && (
                                      <Badge variant="outline" className="text-xs">
                                        +{pattern.nodes_config.length - 3} more
                                      </Badge>
                                    )}
                                  </>
                                ) : (
                                  <Badge variant="outline" className="text-xs text-muted-foreground">
                                    No steps
                                  </Badge>
                                )
                              ) : (
                                pattern.workers_config?.length > 0 ? (
                                  <>
                                    {pattern.workers_config.slice(0, 3).map((worker, index) => (
                                      <Badge key={index} variant="outline" className="text-xs">
                                        {worker.name}
                                      </Badge>
                                    ))}
                                    {pattern.workers_config.length > 3 && (
                                      <Badge variant="outline" className="text-xs">
                                        +{pattern.workers_config.length - 3} more
                                      </Badge>
                                    )}
                                  </>
                                ) : (
                                  <Badge variant="outline" className="text-xs text-muted-foreground">
                                    No workers
                                  </Badge>
                                )
                              )}
                            </div>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </ScrollArea>
              {patternTotalPages > 1 && (
                <div className="flex items-center justify-center gap-2 p-4 border-t">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setPatternCurrentPage(Math.max(1, patternCurrentPage - 1))}
                    disabled={patternCurrentPage === 1}
                  >
                    Previous
                  </Button>
                  <span className="text-sm text-muted-foreground">
                    Page {patternCurrentPage} of {patternTotalPages}
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setPatternCurrentPage(Math.min(patternTotalPages, patternCurrentPage + 1))}
                    disabled={patternCurrentPage === patternTotalPages}
                  >
                    Next
                  </Button>
                </div>
              )}
            </div>
          )}
        </TabsContent>
      </Tabs>
      <div className="flex justify-between items-center mt-4"></div>
      <CreateAgentDialog
        isOpen={isOpen}
        isEdit={isEdit}
        setIsOpen={setIsOpen}
        parsedData={parsedData}
        setParsedData={setParsedData}
        setApiStatus={setApiStatus}
        apiStatus={apiStatus}
        agentsData={agentsData}
      />
      <AgentSelectionDialog
        openAgentSelection={openAgentSelection}
        setOpenAgentSelection={setOpenAgentSelection}
        setParsedData={setParsedData}
        setIsOpen={setIsOpen}
        setIsEdit={setIsEdit}
      />
      
      <AlertDialog open={showDeleteConfirm} onOpenChange={setShowDeleteConfirm}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete Pattern</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure you want to delete &ldquo;{patternToDelete?.name}&rdquo;? This action cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={() => {
              setShowDeleteConfirm(false);
              setPatternToDelete(null);
              setOpenDropdownId(null);
            }}>
              Cancel
            </AlertDialogCancel>
            <AlertDialogAction onClick={confirmDeletePattern} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
