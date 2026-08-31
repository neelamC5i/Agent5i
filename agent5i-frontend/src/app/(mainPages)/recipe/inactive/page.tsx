"use client";

import { Button } from "@/components/ui/button";
import React, { useEffect, useState } from "react";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { useRouter } from "next/navigation";
import {
  DiscIcon,
  TriangleRightIcon,
  PlusIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  MagnifyingGlassIcon,
  Cross2Icon,
  MagicWandIcon
} from "@radix-ui/react-icons";
import { RecipeList } from "../../../../../types/recipe";
import { workflowNodeCount } from "@/lib/recipeWorkflow";
import { getRecipe } from "@/app/services/recipe";
import { semanticSearchHistory } from "@/app/services/recipe";
import { getFolders } from "@/app/services/folders";
import { getShareGroupList } from "@/app/services/recipe";
import SelectMore from "../component/selectmore";
import Folders from "../component/FolderCreate/folders";
import { Input } from "@/components/ui/input";
import AiPromptDialog from "./AiPromptDialog";
import TableSkeletonLoader from "@/components/StaticComponent/tableLoader";
import ImageWithFallback from "@/components/ImageWithFallback";
import { cookieUtils } from "@/lib/cookieUtils";
import { Card, CardHeader, CardContent, CardDescription } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import SemanticSearchResults from "../component/SemanticSearchResults";

const Page = () => {
  const router = useRouter();
  const [recipeList, setRecipeList] = useState<RecipeList[]>([]);
  const [RecipeListCopy, setRecipeListCopy] = useState<RecipeList[]>([]);
  const [folderList, setFolderList] = useState([]);
  const [usersList, setUsersList] = useState([]);

  const [exicutionRecipe, setExicutionRecipe] = useState("");
  const [apiStatus, setApiStatus] = useState(false);
  const [serachText, setSearchText] = useState("");
  const [aiDialogOpen, setAiDialogOpen] = useState(false);
  const [searchMode, setSearchMode] = useState<"filter" | "semantic">("filter");
  const [semanticQuery, setSemanticQuery] = useState("");
  const [semanticResults, setSemanticResults] = useState<any[]>([]);
  const [semanticLoading, setSemanticLoading] = useState(false);
  const [showSemanticResults, setShowSemanticResults] = useState(false);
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
    const filtered = RecipeListCopy.filter((recipe) =>
      recipe.name.toLowerCase().includes(value.toLowerCase())
    );
    setRecipeList(filtered);
    setCurrentPage(1);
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

  const [loading, setLoading] = useState(true); // New loading state

  useEffect(() => {
    setLoading(true); // Set loading to true before API call
    getRecipe("inactive")
      .then((response) => {
        if (Array.isArray(response)) {
          setRecipeList(response);
          setRecipeListCopy(response);
        } else {
          setRecipeList([]);
        }
      })
      .catch((error) => {
        console.error("Error fetching recipes:", error);
        setRecipeList([]);
      })
      .finally(() => {
        setLoading(false);
      });
  }, [apiStatus]);

  useEffect(() => {
    getFolders()
      .then((response) => {
        setFolderList(response);
      })
      .catch((error) => {
        setFolderList([]);
        console.error("Error fetching folders:", error);
      });
      
   getShareGroupList().then((response) => {
     setUsersList(response.data);
   });

  }, []);

  const permissionList = cookieUtils.getJSON("permissions") || {};
  const handleCross = () => {
    setSearchText("");
    setApiStatus(!apiStatus);
  };

  const handleButton = () => {
    router.push("/recipe/inactive/flow");
  };
  // if (loading) {
  //   return <TableSkeletonLoader />;
  // }

  return (
    <div className=" bg-card  rounded-sm" style={{ height: "calc(80vh - 150px)" }}>
      <div className="flex gap-2">
        <Folders setApiStatus={setApiStatus} folders={folderList} />
        <div className="mt-2 p-2 w-full">
          <div>
            <div className="text-primary font-bold text-md">Orchestrator</div>
            {/* Unified search bar with mode selector */}
            <div className="flex justify-between items-center py-2 pr-4 gap-4">
              <div className="flex-1 flex items-center gap-2">
                <select
                  value={searchMode}
                  onChange={(e) => {
                    const mode = e.target.value as "filter" | "semantic";
                    setSearchMode(mode);
                    if (mode === "filter") { clearSemanticSearch(); }
                    else { handleCross(); }
                  }}
                  className="border rounded-md px-2 py-2 text-sm bg-background text-foreground focus:outline-none focus:ring-1 focus:ring-primary cursor-pointer"
                >
                  <option value="filter">Filter by Name</option>
                  <option value="semantic">Search Executions</option>
                </select>
                <div className="w-[45%] min-w-[260px] border rounded flex items-center relative">
                  <Input
                    type="text"
                    value={searchMode === "filter" ? serachText : semanticQuery}
                    placeholder={
                      searchMode === "filter"
                        ? "Type to filter orchestrators..."
                        : "Search across all past executions..."
                    }
                    className="border-0 w-full rounded-md outline-none focus-visible:ring-0 focus-visible:border-0 text-sm pl-2"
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
                  {(searchMode === "filter" ? serachText : semanticQuery) && (
                    <Cross2Icon
                      width="16"
                      height="16"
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
                {permissionList?.["recipe"]?.includes("add_recipe") && (
                  <div className="flex items-center gap-2 ml-auto h-full">
                    <Button
                      onClick={() => setAiDialogOpen(true)}
                      className="text-1lg  rounded-xl flex-wrap gap-2 bg-primary hover:text-secondarybackground"
                    >
                      <MagicWandIcon width="16" height="16" fontWeight="bold" />
                    </Button>

                    <Button
                      className=" text-1lg  rounded-xl flex-wrap gap-2 bg-primary hover:text-secondarybackground"
                      onClick={() => handleButton()}
                    >
                      <PlusIcon fontWeight="bold" width="16" height="16" />
                      Create Orchestrator
                    </Button>
                  </div>
                )}
              </div>
            </div>

            {/* Semantic search results */}
            {showSemanticResults && (
              <div className="pr-4">
                <SemanticSearchResults
                  results={semanticResults}
                  loading={semanticLoading}
                  query={semanticQuery}
                  onClose={clearSemanticSearch}
                />
              </div>
            )}

            {/* Move the card grid to a separate div below the search/header */}

            {loading ? (
              <TableSkeletonLoader />
            ) :
              <div className="pr-4 min-h-[500px]">
                <div className="overflow-y-auto">
                  <div className="w-full">
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 w-full">
                      {paginatedRecipes?.length > 0 ? (
                        paginatedRecipes.map((recipe, index) => {
                          return (
                            <Card
                              key={index}
                              className="flex flex-col h-full shadow-md rounded-xl border-2 bg-gradient-to-br from-transparent via-transparent to-primary/25 relative overflow-hidden"
                            >
                              <CardHeader className="flex flex-row justify-between items-start gap-3 pb-2">
                                <div className="relative">
                                  <div className="absolute inset-0 w-12 h-12 rounded-xl blur-md" />
                                  <div className="flex items-center">
                                    {recipe?.workflow?.nodes?.slice(0, 4)?.map((steps, idx) => (
                                      <TooltipProvider key={idx}>
                                        <Tooltip>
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
                                        {idx < recipe?.workflow?.nodes?.length - 1 && idx < 3 && (
                                          <TriangleRightIcon width="16" height="16" className="text-gray-600" />
                                        )}
                                      </TooltipProvider>
                                    ))}
                                    {workflowNodeCount(recipe?.workflow) > 4 && (
                                      <div className="flex items-center">
                                        <div className="w-8 h-8 m-1 rounded-full flex items-center justify-center bg-gray-200 text-gray-800 font-semibold">
                                          +{workflowNodeCount(recipe?.workflow) - 4}
                                        </div>
                                      </div>
                                    )}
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
                                    type="inactive"
                                    folderList={folderList}
                                    usersList={usersList}
                                  />
                                </div>
                              </CardHeader>
                              <CardContent className="flex flex-col justify-between h-full">
                                <span className=" font-semibold text-primary">{recipe.name}</span>
                                <ScrollArea className="h-20 mb-2">
                                  <CardDescription className="leading-5">{recipe.description}</CardDescription>
                                </ScrollArea>
                                <div className="flex justify-between items-center text-xs text-muted-foreground mt-4 border-t pt-2">
                                  <span>Created by: {recipe.author.first_name}</span>
                                  <span>Created: {formatDate(recipe.created_on)}</span>
                                </div>
                              </CardContent>
                            </Card>
                          );
                        })
                      ) : (
                        <div className="col-span-full">
                          <p className="text-center mt-2">
                            There is no Orchestrator created, click on Create Orchestrator to create it.
                          </p>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            }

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

      <AiPromptDialog aiDialogOpen={aiDialogOpen} setAiDialogOpen={setAiDialogOpen} />
    </div>
  );
};

export default Page;
