import { useState, useEffect, useMemo } from 'react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import ImageWithFallback from '@/components/ImageWithFallback';
import { Agent } from '../../../../../../../types/dashboard';
import { ToolList } from '../../../../../../../types/tools';
import { AgentPattern } from '../../../../pattern/types';
import { ChevronDownIcon, ChevronRightIcon, InfoCircledIcon } from '@radix-ui/react-icons';

interface NodeCategoryListProps {
  data: any[];
  toolsList: any[];
  customAgent: any[];
  patterns?: AgentPattern[];
  utilityNodes: any[];
  stickyNoteTemplate: any;
  onAddAgent: (agent: Agent) => void;
  onAddTool: (tool: ToolList) => void;
  onAddUtilityNode: (node: any) => void;
  onAddStickyNote: (node: any) => void;
  onAddPattern?: (pattern: AgentPattern) => void;
}

const NodeCategoryList: React.FC<NodeCategoryListProps> = ({
  data,
  toolsList,
  customAgent,
  patterns = [],
  utilityNodes,
  stickyNoteTemplate,
  onAddAgent,
  onAddTool,
  onAddUtilityNode,
  onAddStickyNote,
  onAddPattern
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [expandedCategories, setExpandedCategories] = useState<{ [key: string]: boolean }>({});

  const toggleCategory = (categoryId: string) => {
    setExpandedCategories(prev => ({
      ...prev,
      [categoryId]: !prev[categoryId]
    }));
  };

  // Reset expansions when search is cleared
  useEffect(() => {
    if (!searchTerm) {
      setExpandedCategories({});
    }
  }, [searchTerm]);

  // Create flat list of all searchable items when searching
  const allItems = useMemo(() => {
    if (!searchTerm) return null;

    const items: Array<{ type: string; item: any; category?: string; onAdd: (item: any) => void }> = [];

    // Add agents
    data.forEach((agentGrp: any) => {
      agentGrp.agents?.forEach((agent: any) => {
        if (agent.name?.toLowerCase().includes(searchTerm.toLowerCase())) {
          items.push({
            type: 'agent',
            item: agent,
            category: agentGrp.label,
            onAdd: onAddAgent
          });
        }
      });
    });

    // Add tools
    toolsList.forEach((tool: any) => {
      if (tool.name?.toLowerCase().includes(searchTerm.toLowerCase())) {
        items.push({
          type: 'tool',
          item: tool,
          onAdd: onAddTool
        });
      }
    });

    // Add custom agents
    customAgent?.forEach((agent: any) => {
      if (agent.name?.toLowerCase().includes(searchTerm.toLowerCase())) {
        items.push({
          type: 'custom-agent',
          item: agent,
          onAdd: onAddAgent
        });
      }
    });

    // Add patterns
    patterns?.forEach((pattern: any) => {
      if (pattern.name?.toLowerCase().includes(searchTerm.toLowerCase())) {
        items.push({
          type: 'pattern',
          item: pattern,
          onAdd: onAddPattern || (() => {})
        });
      }
    });

    // Add utility nodes
    utilityNodes.forEach((node: any) => {
      if (node.name?.toLowerCase().includes(searchTerm.toLowerCase())) {
        items.push({
          type: 'utility',
          item: node,
          onAdd: onAddUtilityNode
        });
      }
    });

    // Add sticky note
    if (stickyNoteTemplate?.name?.toLowerCase().includes(searchTerm.toLowerCase())) {
      items.push({
        type: 'sticky-note',
        item: stickyNoteTemplate,
        onAdd: onAddStickyNote
      });
    }

    return items;
  }, [searchTerm, data, toolsList, customAgent, patterns, utilityNodes, stickyNoteTemplate, onAddAgent, onAddTool, onAddUtilityNode, onAddStickyNote, onAddPattern]);

  // Highlight search terms
  const highlightText = (text: string) => {
    if (!searchTerm) return text;

    const regex = new RegExp(`(${searchTerm.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
    const parts = text.split(regex);

    return parts.map((part, index) =>
      regex.test(part) ? (
        <span key={index} className="bg-yellow-200 dark:bg-yellow-800 font-semibold">
          {part}
        </span>
      ) : (
        part
      )
    );
  };

  return (
    <div className="max-h-[600px] flex flex-col">
      {/* Search Input */}
      <div className="flex items-center border-b px-3">
        <div className="mr-2 h-4 w-4 shrink-0 opacity-50">
          <svg width="15" height="15" viewBox="0 0 15 15" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M10 6.5C10 8.433 8.433 10 6.5 10C4.567 10 3 8.433 3 6.5C3 4.567 4.567 3 6.5 3C8.433 3 10 4.567 10 6.5ZM9.30884 10.0159C8.53901 10.6318 7.56251 11 6.5 11C4.01472 11 2 8.98528 2 6.5C2 4.01472 4.01472 2 6.5 2C8.98528 2 11 4.01472 11 6.5C11 7.56251 10.6318 8.53901 10.0159 9.30884L12.8536 12.1464C13.0488 12.3417 13.0488 12.6583 12.8536 12.8536C12.6583 13.0488 12.3417 13.0488 12.1464 12.8536L9.30884 10.0159Z" fill="currentColor" fillRule="evenodd" clipRule="evenodd"></path>
          </svg>
        </div>
        <input
          className="flex h-10 w-full rounded-md bg-transparent py-3 text-sm outline-none placeholder:text-muted-foreground disabled:cursor-not-allowed disabled:opacity-50"
          placeholder="Search agents and tools..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
        />
      </div>

      <div className="overflow-y-auto overflow-x-hidden">
        {/* Search Results */}
        {searchTerm && allItems ? (
          <div className="p-2">
            {allItems.length === 0 ? (
              <div className="py-6 text-center text-sm text-muted-foreground">
                No results found for &ldquo;{searchTerm}&rdquo;
              </div>
            ) : (
              <div className="space-y-1">
                {allItems.map((searchItem, index) => (
                  <div
                    key={index}
                    onClick={() => searchItem.onAdd(searchItem.item)}
                    className="flex items-center gap-4 p-2 rounded-md cursor-pointer hover:bg-accent hover:text-accent-foreground"
                  >
                    <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
                      <ImageWithFallback
                        src={searchItem.type === 'pattern' 
                          ? "https://agenthubv1azfiles.blob.core.windows.net/static/pattern-icon.png"
                          : searchItem.item?.image_url || ''
                        }
                        alt={searchItem.item?.name}
                        fallbackText={searchItem.item?.name}
                        className="h-full w-full rounded-full"
                      />
                    </div>
                    <div className="flex-1">
                      <div className="text-sm font-semibold">
                        {highlightText(searchItem.item.name)}
                      </div>
                      {searchItem.type === 'pattern' ? (
                        <div className="text-xs text-muted-foreground">
                          {searchItem.item.pattern_type} • {
                            1 + ((searchItem.item.workers_config?.length || 0) + (searchItem.item.nodes_config?.length || 0))
                          } agents
                        </div>
                      ) : searchItem.category ? (
                        <div className="text-xs text-muted-foreground">
                          {searchItem.category}
                        </div>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          /* Category View - No Search */
          <div className="p-2 space-y-4 ">
            {/* Agents */}
            <div className='border-b'>
              <h3 className="font-medium text-muted-foreground ">Agents</h3>
              {data.map((agentGrp: any, groupIndex: number) => {
                const categoryId = `category-${groupIndex}`;
                const isExpanded = expandedCategories[categoryId];
                const displayCount = agentGrp?.agents?.length || 0;

                return (
                  <div key={groupIndex} className="mb-2">
                    {/* Category Header */}
                    <div
                      className="flex items-center justify-between py-2 px-2 cursor-pointer rounded-md hover:bg-accent"
                      onClick={() => toggleCategory(categoryId)}
                    >
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium">
                          {agentGrp?.label} ({displayCount})
                        </span>
                        {agentGrp?.description && (
                          <TooltipProvider>
                            <Tooltip>
                              <TooltipTrigger
                                asChild
                                onClick={(e) => e.stopPropagation()}
                              >
                                <InfoCircledIcon className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                              </TooltipTrigger>
                              <TooltipContent className='p-2 bg-gray-400 rounded-xl'>
                                <p className="max-w-xs">{agentGrp.description}</p>
                              </TooltipContent>
                            </Tooltip>
                          </TooltipProvider>
                        )}
                      </div>
                      {isExpanded ? (
                        <ChevronDownIcon className="h-4 w-4 text-muted-foreground" />
                      ) : (
                        <ChevronRightIcon className="h-4 w-4 text-muted-foreground" />
                      )}
                    </div>

                    {/* Category Agents */}
                    {isExpanded && (
                      <div className="px-2">
                        {agentGrp?.agents?.map((agent: any, index: number) => (
                          <div
                            key={`${groupIndex}-${index}`}
                            onClick={() => onAddAgent(agent)}
                            className="flex items-center gap-4 p-2 rounded-md cursor-pointer hover:bg-accent hover:text-accent-foreground"
                          >
                            <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
                              <ImageWithFallback
                                src={agent?.image_url}
                                alt={agent?.name}
                                fallbackText={agent?.name}
                                className="h-full w-full rounded-full"
                              />
                            </div>
                            <span className="text-sm font-semibold text-popover-foreground">
                              {agent.name}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Tools */}
            <div className='border-b'>
              <h3 className="font-medium text-sm  text-muted-foreground ">Tools</h3>
              <div
                className="flex items-center justify-between py-2 px-2 cursor-pointer rounded-md hover:bg-accent"
                onClick={() => toggleCategory('tools')}
              >
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium">
                    Tools ({toolsList.length})
                  </span>
                  <TooltipProvider>
                    <Tooltip>
                      <TooltipTrigger asChild onClick={(e) => e.stopPropagation()}>
                        <InfoCircledIcon className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                      </TooltipTrigger>
                      <TooltipContent className='p-2  bg-gray-400 rounded-xl'>
                        <span className="max-w-xs">Available tools for your workflow</span>
                      </TooltipContent>
                    </Tooltip>
                  </TooltipProvider>
                </div>
                {expandedCategories['tools'] ? (
                  <ChevronDownIcon className="h-4 w-4 text-muted-foreground" />
                ) : (
                  <ChevronRightIcon className="h-4 w-4 text-muted-foreground" />
                )}
              </div>

              {expandedCategories['tools'] && (
                <div className="ml-4 space-y-1">
                  {toolsList.map((tool: any, index: number) => (
                    <div
                      key={index}
                      onClick={() => onAddTool(tool)}
                      className="flex items-center gap-4 p-2 rounded-md cursor-pointer hover:bg-accent hover:text-accent-foreground"
                    >
                      <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
                        <ImageWithFallback
                          src={tool.image_url}
                          alt={tool.name}
                          fallbackText={tool.name}
                          className="h-full w-full rounded-full"
                        />
                      </div>
                      <span className="text-sm font-semibold text-popover-foreground">
                        {tool.name}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Custom Agents */}
            {customAgent && customAgent.length > 0 && (
              <div className='border-b'>
                <h3 className="font-medium text-sm  text-muted-foreground ">Custom Agents</h3>
                <div
                  className="flex items-center justify-between py-2 px-2 cursor-pointer rounded-md hover:bg-accent"
                  onClick={() => toggleCategory('custom-agents')}
                >
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium">
                      Custom Agents ({customAgent.length})
                    </span>
                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger asChild onClick={(e) => e.stopPropagation()}>
                          <InfoCircledIcon className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                        </TooltipTrigger>
                        <TooltipContent className='p-2  bg-gray-400 rounded-xl'>
                          <span className="text-sm">
                            Your personalized AI agents
                          </span>
                        </TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                  </div>
                  {expandedCategories['custom-agents'] ? (
                    <ChevronDownIcon className="h-4 w-4 text-muted-foreground" />
                  ) : (
                    <ChevronRightIcon className="h-4 w-4 text-muted-foreground" />
                  )}
                </div>

                {expandedCategories['custom-agents'] && (
                  <div className="ml-4 space-y-1">
                    {customAgent.map((agent: any, index: number) => (
                      <div
                        key={index}
                        onClick={() => onAddAgent(agent)}
                        className="flex items-center gap-4 p-2 rounded-md cursor-pointer hover:bg-accent hover:text-accent-foreground"
                      >
                        <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
                          <ImageWithFallback
                            src={agent?.image_url || ''}
                            alt={agent?.name}
                            fallbackText={agent?.name}
                            className="h-full w-full rounded-full"
                          />
                        </div>
                        <span className="text-sm font-semibold text-popover-foreground">
                          {agent.name}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Agent Patterns */}
            {patterns && patterns.length > 0 && onAddPattern && (
              <div className='border-b'>
                <h3 className="font-medium text-sm text-muted-foreground">Agent Patterns</h3>
                <div
                  className="flex items-center justify-between py-2 px-2 cursor-pointer rounded-md hover:bg-accent"
                  onClick={() => toggleCategory('patterns')}
                >
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium">
                      Patterns ({patterns.length})
                    </span>
                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger asChild onClick={(e) => e.stopPropagation()}>
                          <InfoCircledIcon className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                        </TooltipTrigger>
                        <TooltipContent className='p-2 bg-gray-400 rounded-xl'>
                          <span className="text-sm">
                            Multi-agent patterns with supervisor and workers
                          </span>
                        </TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                  </div>
                  {expandedCategories['patterns'] ? (
                    <ChevronDownIcon className="h-4 w-4 text-muted-foreground" />
                  ) : (
                    <ChevronRightIcon className="h-4 w-4 text-muted-foreground" />
                  )}
                </div>

                {expandedCategories['patterns'] && (
                  <div className="ml-4 space-y-1">
                    {patterns.map((pattern: AgentPattern, index: number) => (
                      <div
                        key={index}
                        onClick={() => onAddPattern(pattern)}
                        className="flex items-center gap-4 p-2 rounded-md cursor-pointer hover:bg-accent hover:text-accent-foreground"
                      >
                        <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
                          <ImageWithFallback
                            src="https://agenthubv1azfiles.blob.core.windows.net/static/pattern-icon.png"
                            alt={pattern?.name}
                            fallbackText={pattern?.name}
                            className="h-full w-full rounded-full"
                          />
                        </div>
                        <div className="flex flex-col">
                          <span className="text-sm font-semibold text-popover-foreground">
                            {pattern.name}
                          </span>
                          <span className="text-xs text-muted-foreground">
                            {pattern.pattern_type} • {
                              1 + ((pattern.workers_config?.length || 0) + (pattern.nodes_config?.length || 0))
                            } agents
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Others */}
            <div className='border-b'>
              <h3 className="font-medium text-sm text-muted-foreground">Others</h3>
              <div
                className="flex items-center justify-between py-2 px-2 cursor-pointer rounded-md hover:bg-accent"
                onClick={() => toggleCategory('others')}
              >
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium">
                    Others ({utilityNodes.length + (stickyNoteTemplate ? 1 : 0)})
                  </span>
                  <TooltipProvider>
                    <Tooltip>
                      <TooltipTrigger asChild onClick={(e) => e.stopPropagation()}>
                        <InfoCircledIcon className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                      </TooltipTrigger>
                      <TooltipContent className='p-2  bg-gray-400 rounded-xl'>
                        <span className="text-sm">
                          Utility nodes and additional components
                        </span>
                      </TooltipContent>
                    </Tooltip>
                  </TooltipProvider>
                </div>
                {expandedCategories['others'] ? (
                  <ChevronDownIcon className="h-4 w-4 text-muted-foreground" />
                ) : (
                  <ChevronRightIcon className="h-4 w-4 text-muted-foreground" />
                )}
              </div>

              {expandedCategories['others'] && (
                <div className="ml-4 space-y-1">
                  {utilityNodes.map((node, index) => (
                    <div
                      key={index}
                      onClick={() => onAddUtilityNode(node)}
                      className="flex items-center gap-4 p-2 rounded-md cursor-pointer hover:bg-accent hover:text-accent-foreground"
                    >
                      <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
                        <ImageWithFallback
                          src=""
                          alt={node?.name}
                          fallbackText={node?.name}
                          className="h-full w-full rounded-full"
                        />
                      </div>
                      <span className="text-sm font-semibold text-popover-foreground">
                        {node?.name || ''}
                      </span>
                    </div>
                  ))}
                  {stickyNoteTemplate && (
                    <div
                      onClick={() => onAddStickyNote(stickyNoteTemplate)}
                      className="flex items-center gap-4 p-2 rounded-md cursor-pointer hover:bg-accent hover:text-accent-foreground"
                    >
                      <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
                        <ImageWithFallback
                          src=""
                          alt={stickyNoteTemplate?.name}
                          fallbackText={stickyNoteTemplate?.name}
                          className="h-full w-full rounded-full"
                        />
                      </div>
                      <span className="text-sm font-semibold text-popover-foreground">
                        {stickyNoteTemplate?.name || ''}
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default NodeCategoryList;