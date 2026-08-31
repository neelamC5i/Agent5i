"use client";

import { Button } from "@/components/ui/button";
import React, { useEffect, useState } from "react";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import {
  DiscIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  MagnifyingGlassIcon,
  Cross2Icon,
} from "@radix-ui/react-icons";
import { RecipeList } from "../../../../../types/recipe";
import { workflowNodeCount } from "@/lib/recipeWorkflow";
import { getRecipe, removeScheduleById } from "@/app/services/recipe";
import { semanticSearchHistory } from "@/app/services/recipe";
import SelectMore from "../component/selectmore";
import SchedularDialog from "./scheduleRecipeDialog";
import ScheduleListPopover from "./ScheduleListPopover";
import { Card, CardHeader, CardContent, CardDescription } from "@/components/ui/card";

import { useToast } from "@/hooks/use-toast";
import ImageWithFallback from "@/components/ImageWithFallback";
import { cookieUtils } from "@/lib/cookieUtils";
import TableSkeletonLoader from "@/components/StaticComponent/tableLoader";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Input } from "@/components/ui/input";
import SemanticSearchResults from "../component/SemanticSearchResults";

const Page = () => {
  const { toast } = useToast();
  const [recipeList, setRecipeList] = useState<RecipeList[]>([]);
  const [recipeListCopy, setRecipeListCopy] = useState<RecipeList[]>([]);
  const [searchText, setSearchText] = useState("");

  const [exicutionRecipe, setExicutionRecipe] = useState("");
  const [apiStatus, setApiStatus] = useState(false);
  const [openScheduler, setOpenScheduler] = useState(false);
  const [schedulerRecipe, setSchedulerRecipe] = useState<RecipeList | null>(null);
  const [semanticQuery, setSemanticQuery] = useState("");
  const [semanticResults, setSemanticResults] = useState<any[]>([]);
  const [semanticLoading, setSemanticLoading] = useState(false);
  const [showSemanticResults, setShowSemanticResults] = useState(false);
  const [searchMode, setSearchMode] = useState<"filter" | "semantic">("filter");

  const openScheduleDialog = (recipe: RecipeList) => {
    setSchedulerRecipe(recipe);
    setOpenScheduler(true);
  };
  const rowsPerPage = 9;
  const [currentPage, setCurrentPage] = useState(1);
  const totalPages = Math.ceil(recipeList?.length / rowsPerPage);
  const paginatedRecipes = recipeList?.slice((currentPage - 1) * rowsPerPage, currentPage * rowsPerPage);

  const handlePageChange = (newPage: any) => {
    setCurrentPage(newPage);
  };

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

  const handleSearchText = (e: any) => {
    const value = e.target.value;
    setSearchText(value);
    const filtered = recipeListCopy.filter((recipe) =>
      recipe.name.toLowerCase().includes(value.toLowerCase())
    );
    setRecipeList(filtered);
    setCurrentPage(1);
  };

  const handleCross = () => {
    setSearchText("");
    setRecipeList(recipeListCopy);
  };

  const handleSemanticSearch = () => {
    if (!semanticQuery.trim()) return;
    setSemanticLoading(true);
    setShowSemanticResults(true);
    semanticSearchHistory(semanticQuery.trim())
      .then((response) => {
        setSemanticResults(Array.isArray(response) ? response : response?.results ?? []);
      })
      .catch((error) => {
        console.error("Semantic search error:", error);
        setSemanticResults([]);
      })
      .finally(() => {
        setSemanticLoading(false);
      });
  };

  const clearSemanticSearch = () => {
    setSemanticQuery("");
    setSemanticResults([]);
    setShowSemanticResults(false);
  };

  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    const fetchRecipes = async () => {
      setIsLoading(true);
      try {
        const response = await getRecipe("active");
        const recipeData = Array.isArray(response) ? response : [];
        setRecipeList(recipeData);
        setRecipeListCopy(recipeData);
        setApiStatus(false);
      } catch (error) {
        console.error("Error fetching recipes:", error);
        setRecipeList([]);
        setRecipeListCopy([]);
      } finally {
        setIsLoading(false);
      }
    };

    fetchRecipes();
  }, [apiStatus]);

  const permissionList = cookieUtils.getJSON("permissions") || {};
  const removeOneSchedule = async (recipeId: number, scheduleId: string) => {
    try {
      const response = await removeScheduleById(recipeId, scheduleId);
      toast({
        title: response.ok ? "Schedule Removed" : "Failed to remove",
        description: response.ok ? "The schedule has been removed." : "There was an error removing the schedule.",
        variant: response.ok ? "success" : "destructive",
        duration: 2000,
      });
    } catch {
      toast({ title: "Failed to remove schedule", variant: "destructive", duration: 2000 });
    } finally {
      setApiStatus(!apiStatus);
    }
  };

  if (isLoading) {
    return (
      <div className=" mt-2 bg-card p-2 rounded-sm" style={{ height: "calc(80vh - 150px)" }}>
        <div>
          <div className="text-primary font-bold text-xl mx-4 p-2 border-b"> Active Orchestrator</div>
          <TableSkeletonLoader />
        </div>
      </div>
    );
  }

  return (
    <div className=" mt-2 bg-card p-2 rounded-sm" style={{ height: "calc(80vh - 150px)" }}>
      <div>
        <div className="text-primary font-bold text-xl mx-4 p-2 border-b"> Active Orchestrator</div>

        {/* Unified search bar with mode selector */}
        <div className="flex justify-between items-center pr-2 pb-2 p-4 gap-4">
          <div className="flex-1 flex items-center gap-2">
            <select
              value={searchMode}
              onChange={(e) => {
                const mode = e.target.value as "filter" | "semantic";
                setSearchMode(mode);
                if (mode === "filter") { clearSemanticSearch(); }
                else { handleCross(); }
              }}
              className="border-2 rounded-md px-2 py-2 text-sm bg-background text-foreground focus:outline-none focus:ring-1 focus:ring-primary cursor-pointer"
            >
              <option value="filter">Filter by Name</option>
              <option value="semantic">Search Executions</option>
            </select>
            <div className="w-[45%] min-w-[260px] border-2 rounded flex items-center relative">
              <Input
                type="text"
                value={searchMode === "filter" ? searchText : semanticQuery}
                placeholder={
                  searchMode === "filter"
                    ? "Type to filter orchestrators..."
                    : "Search across all past executions..."
                }
                className="border-0 w-full rounded-md"
                onKeyDown={(e) => {
                  if (e.key === "Enter" && searchMode === "semantic") {
                    handleSemanticSearch();
                  }
                }}
                onChange={(e) => {
                  if (searchMode === "filter") {
                    handleSearchText(e);
                  } else {
                    setSemanticQuery(e.target.value);
                  }
                }}
              />
              {(searchMode === "filter" ? searchText : semanticQuery) && (
                <Cross2Icon
                  width="20"
                  height="20"
                  onClick={searchMode === "filter" ? handleCross : clearSemanticSearch}
                  className={`absolute ${searchMode === "semantic" ? "right-12" : "right-3"} cursor-pointer`}
                />
              )}
              {searchMode === "semantic" && (
                <Button
                  size="sm"
                  className="absolute right-0 rounded-none rounded-r bg-primary hover:text-secondarybackground h-full px-3"
                  onClick={handleSemanticSearch}
                >
                  <MagnifyingGlassIcon fontWeight="bold" width="16" height="16" />
                </Button>
              )}
            </div>
          </div>
        </div>

        {/* Semantic search results */}
        {showSemanticResults && (
          <div className="px-4 pb-2">
            <SemanticSearchResults
              results={semanticResults}
              loading={semanticLoading}
              query={semanticQuery}
              onClose={clearSemanticSearch}
            />
          </div>
        )}
        
        <div>
          <div className="p-4 min-h-[500px]">
            <div className=" overflow-y-auto">
              {/* --- Card Grid Start --- */}
              <div className="w-full">
                <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 w-full">
                  {paginatedRecipes?.length > 0 ? (
                    paginatedRecipes.map((recipe, index) => (
                      <Card
                        key={index}
                        className="flex flex-col h-full shadow-md rounded-xl border-2 bg-gradient-to-br from-transparent via-transparent to-primary/25 relative overflow-hidden"
                      >
                        <CardHeader className="flex flex-row justify-between items-start gap-3 pb-2">
                          <div className="flex-1">
                            <div className="flex items-center  mb-2">
                              <TooltipProvider>
                                <div className="flex items-center">
                                  {recipe?.workflow?.nodes?.slice(0, 4)?.map((steps, idx) => (
                                    <Tooltip key={idx}>
                                      <TooltipTrigger>
                                        <div className="w-8 h-8 m-1 border-2 rounded-full flex items-center justify-center">
                                          <ImageWithFallback
                                            src={steps?.data?.image_url}
                                            className="rounded-full object-contain"
                                            alt={steps?.data?.name}
                                            fallbackText={steps?.data?.name}
                                          />
                                        </div>
                                      </TooltipTrigger>
                                      <TooltipContent className="p-1 bg-gray-400">
                                        <p className="text-sm">{steps?.data?.name}</p>
                                      </TooltipContent>
                                    </Tooltip>
                                  ))}
                                  {workflowNodeCount(recipe?.workflow) > 4 && (
                                    <div className="flex items-center">
                                      <div className="w-8 h-8 m-1 rounded-full flex items-center justify-center bg-gray-200 text-gray-800 font-semibold">
                                        +{workflowNodeCount(recipe?.workflow) - 4}
                                      </div>
                                    </div>
                                  )}
                                </div>
                              </TooltipProvider>
                            </div>
                          </div>
                          <div className="mt-auto flex justify-end gap-2">
                            {exicutionRecipe === recipe?.name && (
                              <div className="flex items-center space-x-2 cursor-pointer hover:bg-gray-100 px-2 py-1 rounded">
                                <DiscIcon width="20" height="20" fontWeight="bold" color="orange" />
                                <span className="text-sm font-semibold">Running..</span>
                              </div>
                            )}
                            <SelectMore
                              selectedRecipe={recipe}
                              exicutionRecipe={exicutionRecipe}
                              setExicutionRecipe={setExicutionRecipe}
                              setApiStatus={setApiStatus}
                              permissionList={permissionList}
                              type="active"
                              hideSchedulerDialog
                              onScheduleClick={() => openScheduleDialog(recipe)}
                            />
                          </div>
                        </CardHeader>
                        <CardContent className="flex flex-col justify-between flex-1">
                          <div className="flex flex-col gap-1 mb-1">
                            <span className="font-semibold text-primary">{recipe.name}</span>
                            {(recipe?.schedules?.length ?? 0) > 0 && (
                              <ScheduleListPopover
                                recipe={recipe}
                                onRemoveSchedule={removeOneSchedule}
                                onAddSchedule={openScheduleDialog}
                              />
                            )}
                          </div>
                          <ScrollArea className="h-20 mb-2">
                            <CardDescription className="leading-5">{recipe.description}</CardDescription>
                          </ScrollArea>
                          <div className="flex justify-between items-center text-xs text-muted-foreground mt-4 border-t pt-2">
                            <span>Created by: {recipe.author.first_name}</span>
                            <span>Created: {formatDate(recipe.created_on)}</span>
                          </div>
                        </CardContent>
                      </Card>
                    ))
                  ) : (
                    <div className="col-span-full">
                      <p className="text-center mt-2">
                        There is no active orchestrator yet,Move an inactive orchestrator here to schedule it.
                      </p>
                    </div>
                  )}
                </div>
              </div>
              {/* --- Card Grid End --- */}
            </div>
          </div>
          {totalPages > 1 && (
            <div className="flex justify-center items-center mt-4">
              <div className="border-2 rounded-lg flex items-center">
                <Button
                  variant="secondary"
                  onClick={() => handlePageChange(currentPage - 1)}
                  disabled={currentPage <= 1}
                  className={" text-1lg rounded-lg px-4 flex-wrap gap-2 text-primary"}
                >
                  <ChevronLeftIcon fontWeight="bold" width="16" height="16" /> Previous
                </Button>
                <span className="px-4 py-1">
                  Page {currentPage} of {totalPages}
                </span>
                <Button
                  variant="secondary"
                  onClick={() => handlePageChange(currentPage + 1)}
                  disabled={currentPage === totalPages}
                  className={" text-1lg rounded-lg px-4 flex-wrap gap-2 text-primary "}
                >
                  <ChevronRightIcon fontWeight="bold" width="16" height="16" /> Next
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>

      <SchedularDialog
        openScheduler={openScheduler}
        setOpenScheduler={setOpenScheduler}
        selectedRecipe={schedulerRecipe}
        setApiStatus={setApiStatus}
      />
    </div>
  );
};

export default Page;
