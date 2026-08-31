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
  Cross2Icon
} from "@radix-ui/react-icons";
import { RecipeList } from "../../../../../../types/recipe";
import { workflowNodeCount } from "@/lib/recipeWorkflow";
import { getFolderRecipe } from "@/app/services/recipe";
import { getFolders } from "@/app/services/folders";
import { getShareGroupList } from "@/app/services/recipe";
import SelectMore from "../../component/selectmore";
import { Input } from "@/components/ui/input";
import Folders from "../../component/FolderCreate/folders";
import { cookieUtils } from "@/lib/cookieUtils";
import ImageWithFallback from "@/components/ImageWithFallback";

const Page = ({ params }: { params: { id: string } }) => {
  const router = useRouter();
  const [recipeList, setRecipeList] = useState<RecipeList[]>([]);
  const [folderList, setFolderList] = useState([]);
    const [usersList, setUsersList] = useState([]);
  const [exicutionRecipe, setExicutionRecipe] = useState("");
  const [apiStatus, setApiStatus] = useState(false);
  const rowsPerPage = 5;
  const [currentPage, setCurrentPage] = useState(1);
  const totalPages = Math.ceil(recipeList?.length / rowsPerPage);
  const paginatedRecipes = recipeList?.slice((currentPage - 1) * rowsPerPage, currentPage * rowsPerPage);
  const [serachText, setSearchText] = useState("");

  const serachRecipe = () => {
    const filterSerachData = recipeList.filter((recipe) =>
      recipe.name.toLowerCase().includes(serachText.toLowerCase())
    );
    setRecipeList(filterSerachData);
  };
  const handleSearchText = (e: any) => {
    setSearchText(e.target.value);
  };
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
  useEffect(() => {
    getFolderRecipe("inactive", decodeURIComponent(params?.id))
      .then((response) => {
        if (Array.isArray(response)) {
          setApiStatus(false);
          setRecipeList(response);
        } else {
          setRecipeList([]);
        }
      })
      .catch((error) => {
        console.error("Error fetching recipes:", error);
        setRecipeList([]);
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

  return (
    <div className="  bg-card  rounded-sm" style={{ height: "calc(80vh - 150px)" }}>
      <div className="flex gap-2 ">
        <Folders setApiStatus={setApiStatus} folders={folderList} />
        <div className="mt-2  p-2 w-full">
          <div>
            <div className="flex justify-between pr-2 pb-2 p-2 items-center">
              <div className="text-primary font-bold text-md  "> {decodeURIComponent(params?.id)}</div>
              <div className="w-[35%] flex items-center gap-2">
                <div className="w-[80%] border-2 rounded-l flex items-center relative">
                  <Input
                    type="text"
                    value={serachText}
                    placeholder="search..."
                    className="border-0 pr-8 w-full"
                    onChange={handleSearchText}
                  />
                  {serachText && (
                    <Cross2Icon
                      width="20"
                      height="20"
                      onClick={handleCross}
                      className="absolute right-2 cursor-pointer"
                    />
                  )}
                </div>
                <Button
                  size="sm"
                  className={" rounded-xl    bg-primary hover:text-secondarybackground"}
                  onClick={serachRecipe}
                >
                  <MagnifyingGlassIcon fontWeight="bold" width="16" height="16" /> Search
                </Button>
              </div>
            </div>
            <div className="flex flex-row pr-6 p-2 justify-end items-center">
              {permissionList?.["recipe"].includes("add_recipe") && (
                <div className="w-full flex justify-end items-center ">
                  <Button
                    size="sm"
                    className={" text-1lg rounded-xl  flex-wrap gap-2 bg-primary hover:text-secondarybackground"}
                    onClick={() => handleButton()}
                  >
                    <PlusIcon fontWeight="bold" width="16" height="16" />
                    Create Orchestrator
                  </Button>
                </div>
              )}
            </div>
            {/* Card grid view */}
            <div className="pr-4 min-h-[500px]">
              <div className="overflow-y-auto">
                <div className="w-full">
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 w-full">
                    {paginatedRecipes?.length > 0 ? (
                      paginatedRecipes.map((recipe, index) => (
                        <div
                          key={index}
                          className="flex flex-col h-full shadow-md rounded-xl border-2 bg-gradient-to-br from-transparent via-transparent to-primary/25 relative overflow-hidden"
                        >
                          <div className="flex flex-row justify-between items-start gap-3 p-4 pb-2">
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
                          </div>
                          <div className="flex flex-col flex-1 px-4 pb-4">
                            <span className=" font-semibold text-primary">{recipe.name}</span>
                            <div className="h-20 mb-2 overflow-y-auto">
                              <p className="leading-5 text-muted-foreground">{recipe.description}</p>
                            </div>
                            <div className="flex justify-between items-center text-xs text-muted-foreground mt-4 border-t pt-2">
                              <span>Created by: {recipe.author.first_name}</span>
                              <span>Created: {formatDate(recipe.created_on)}</span>
                            </div>
                          </div>
                        </div>
                      ))
                    ) : (
                      <div className="col-span-full">
                        <p className="text-center mt-2">
                          There is no recipe created, click on Create Orchestrator to create it.
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              </div>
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
    </div>
  );
};

export default Page;
