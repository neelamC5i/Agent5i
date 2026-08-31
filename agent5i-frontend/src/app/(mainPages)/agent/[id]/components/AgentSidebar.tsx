"use client";
import { useState, useEffect } from "react";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
// import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { History, Settings, Trash2, Plus, MessageSquare } from "lucide-react";
import { Messages } from "../../../../../../types/dashboard";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { fetchAgentTabDetails, fetchTabHistory, deleteTabHistory, TabDetail } from "@/app/services/chatSessions";
import { useToast } from "@/hooks/use-toast";

interface AgentSidebarProps {
  inputs: any[];
  renderInputField: (input: any, index: number) => React.ReactNode;
  chatHistory: Messages;
  agentName: string;
  currentSessionId: string | null;
  onSessionChange: (sessionId: string | null, chatHistory: Messages) => void;
  onNewSession: () => void;
  onMemoriesLoaded?: (memories: string) => void;
  refreshTrigger?: number;
}

const AgentSidebar: React.FC<AgentSidebarProps> = ({
  inputs,
  renderInputField,
  agentName,
  currentSessionId,
  onSessionChange,
  onNewSession,
  onMemoriesLoaded,
  refreshTrigger,
}) => {
  const [tabs, setTabs] = useState<TabDetail[]>([]);
  const [loadingTabs, setLoadingTabs] = useState(false);
  const [loadingSession, setLoadingSession] = useState(false);
  const { toast } = useToast();

  // Helper function to truncate tab names to a few words
  const truncateTabName = (name: string, maxWords: number = 3): string => {
    if (!name) return '';
    const words = name.trim().split(/\s+/);
    if (words.length <= maxWords) return name;
    return words.slice(0, maxWords).join(' ') + '...';
  };

  // Fetch tabs when component mounts or when refreshTrigger changes
  useEffect(() => {
    fetchTabs();
  }, [agentName, refreshTrigger]);

  const fetchTabs = async () => {
    if (!agentName) return;
    
    setLoadingTabs(true);
    try {
      const response = await fetchAgentTabDetails(agentName);
      setTabs(response.tabs || []);
      if (response.memories && onMemoriesLoaded) {
        onMemoriesLoaded(response.memories);
      }
    } catch (error) {
      console.error("Error fetching tabs:", error);
      toast({
        title: "Error",
        description: "Failed to load previous conversations",
        variant: "destructive",
        duration: 2000
      });
    } finally {
      setLoadingTabs(false);
    }
  };

  const handleSessionClick = async (tab: TabDetail) => {
    if (currentSessionId === tab.tab_id) return; // Already selected
    
    setLoadingSession(true);
    try {
      const response = await fetchTabHistory(tab.id);
      
      // Convert the API format to our Messages format
      const convertedHistory: Messages = response.chat_history.map((msg: {
        role: string;
        content?: string;
        message?: string;
        file_names?: string[];
        fileNames?: string[];
      }) => ({
        from: msg.role === "user" ? "user" : "ai",
        message: msg.content ?? msg.message ?? "",
        fileNames: msg.file_names ?? msg.fileNames,
      }));
      
      onSessionChange(tab.tab_id, convertedHistory);
    } catch (error) {
      console.error("Error fetching session history:", error);
      toast({
        title: "Error", 
        description: "Failed to load conversation history",
        variant: "destructive",
        duration: 2000
      });
    } finally {
      setLoadingSession(false);
    }
  };

  const handleNewSession = () => {
    onNewSession();
    // Optionally refresh tabs to include any new session
    // fetchTabs();
  };

  const handleDeleteTab = async (tab: TabDetail) => {
    try {
      await deleteTabHistory(tab.id);
      
      // If the deleted tab was the current session, reset to new session
      if (currentSessionId === tab.tab_id) {
        onNewSession();
      }
      
      // Refresh the tabs list
      fetchTabs();
      
      // // If no tabs remaining, refresh the page to start fresh
      // if (tabs.length <= 1) {
      //   window.location.reload();
      //   return;
      // }
      
      toast({
        title: "Success",
        description: "Conversation deleted successfully",
        variant: "default",
        duration: 2000
      });
    } catch (error) {
      console.error("Error deleting tab:", error);
      toast({
        title: "Error",
        description: "Failed to delete conversation",
        variant: "destructive", 
        duration: 2000
      });
    }
  };
  return (
    <div className="w-72 h-full border-r bg-card flex flex-col">
      {/* Scrollable Content */}
      <ScrollArea className="flex-1">
        <div className="px-3 py-2">
          <Accordion type="multiple" defaultValue={["inputs", "history"]} className="w-full space-y-2">
            {/* Input Configuration */}
            <AccordionItem value="inputs" className="border rounded-md">
              <AccordionTrigger className="text-sm font-medium px-3 py-2 hover:bg-muted/20">
                <div className="flex items-center gap-2">
                  <Settings className="h-4 w-4 text-muted-foreground" />
                  <span>Input Configuration</span>
                </div>
              </AccordionTrigger>
              <AccordionContent className="px-3 pb-2">
                <div className="space-y-2 pt-1">
                  {inputs.map((input: any, index: number) => (
                    <div key={index} className="space-y-1">
                      <label className="block text-xs font-medium text-muted-foreground">{input.title}</label>
                      {renderInputField(input, index)}
                    </div>
                  ))}
                </div>
              </AccordionContent>
            </AccordionItem>

            {/* Chat History */}
            <AccordionItem value="history" className="border rounded-md">
              <AccordionTrigger className="text-sm font-medium px-3 py-2 hover:bg-muted/20">
                <div className="flex items-center gap-2">
                  <History className="h-4 w-4 text-muted-foreground" />
                  <span>Chat History ({tabs.length})</span>
                </div>
              </AccordionTrigger>
              <AccordionContent className="px-3 pb-2">
                <div className="space-y-2 pt-1">
                  {/* New Chat Button */}
                  <Button
                    onClick={handleNewSession}
                    variant="outline"
                    size="sm"
                    className="w-full justify-center gap-2 h-8 text-xs"
                  >
                    <Plus className="h-3 w-3" />
                    New Chat
                  </Button>
                  
                  <div className="space-y-1 max-h-60 overflow-y-auto">
                    {loadingTabs ? (
                      <div className="flex items-center justify-center py-4 text-xs text-muted-foreground">
                        <div className="w-3 h-3 border border-primary border-t-transparent rounded-full animate-spin mr-2"></div>
                        Loading...
                      </div>
                    ) : tabs.length === 0 ? (
                      <div className="text-center py-4">
                        <MessageSquare className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
                        <p className="text-xs text-muted-foreground">No conversations</p>
                      </div>
                    ) : (
                      tabs.map((tab) => (
                        <div 
                          key={tab.id}
                          className={`relative flex items-center gap-2 p-2 rounded cursor-pointer group transition-colors ${
                            currentSessionId === tab.tab_id 
                              ? "bg-primary/10 border-l-2 border-l-primary" 
                              : "hover:bg-muted/50"
                          } ${loadingSession ? "opacity-50 pointer-events-none" : ""}`}
                          onClick={() => handleSessionClick(tab)}
                        >
                          <MessageSquare className="h-3 w-3 text-muted-foreground flex-shrink-0" />
                          <div className="flex-1 min-w-0">
                            <p className="text-xs font-medium truncate" title={tab.tab_name}>
                              {truncateTabName(tab.tab_name)}
                            </p>
                          </div>
                          
                          {/* Actions menu */}
                          <DropdownMenu>
                            <DropdownMenuTrigger asChild onClick={(e) => e.stopPropagation()}>
                              <Button variant="ghost" className="h-6 w-6 p-0 opacity-0 group-hover:opacity-100">
                                <span className="sr-only">Menu</span>
                                <svg className="h-3 w-3" fill="currentColor" viewBox="0 0 20 20">
                                  <path d="M10 6a2 2 0 110-4 2 2 0 010 4zM10 12a2 2 0 110-4 2 2 0 010 4zM10 18a2 2 0 110-4 2 2 0 010 4z" />
                                </svg>
                              </Button>
                            </DropdownMenuTrigger>
                            <DropdownMenuContent align="end">
                              {/* <DropdownMenuItem onClick={(e) => e.stopPropagation()}>
                                Rename
                              </DropdownMenuItem> */}
                              <DropdownMenuItem
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleDeleteTab(tab);
                                }}
                                className="text-destructive"
                              >
                                <Trash2 className="mr-2 h-3 w-3" />
                                Delete
                              </DropdownMenuItem>
                            </DropdownMenuContent>
                          </DropdownMenu>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </AccordionContent>
            </AccordionItem>

          </Accordion>
        </div>
      </ScrollArea>
    </div>
  );
};

export default AgentSidebar;