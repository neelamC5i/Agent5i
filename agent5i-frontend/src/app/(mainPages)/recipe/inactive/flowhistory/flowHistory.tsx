"use client";

import { useState, useEffect, useCallback } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

import {
  CheckCircledIcon,
  CrossCircledIcon,
  AvatarIcon,
  ArrowRightIcon,
  MinusCircledIcon,
  SymbolIcon,
  PlayIcon
} from "@radix-ui/react-icons";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { getRecipeHistory } from "@/app/services/recipe";

function getStepStatus(stepwiseStatus: any[], stepNumber: number): string | undefined {
  if (!stepwiseStatus || stepwiseStatus.length === 0) return undefined;
  const entries = stepwiseStatus.filter((s: any) => s.step === stepNumber);
  return entries.length > 0 ? entries[entries.length - 1]?.status : undefined;
}
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

import { cn } from "@/lib/utils";
// import HistoryNodeFlow from "../../component/history/historyNodeFlow";
import { useRouter } from "next/navigation";
import { getTokenUsage } from "@/app/services/tokenUsage";
import { LucideCoins, LucideDollarSign } from "lucide-react";
import ImageWithFallback from "@/components/ImageWithFallback";

function FlowHistory({ selectedRecipe }: any) {
  const [recipeHistory, setRecipeHistory] = useState<any[]>([]);
  // const [selectedHistory, setSelectedHistory] = useState(null);
  const [loading, setLoading] = useState(false);
  const [tokenUsage, setTokenUsage] = useState<any>();
  const router = useRouter();

  useEffect(() => {
    getTokenUsage(JSON.stringify({ recipe_id: selectedRecipe?.id }))
      .then(async (response) => {
        const result = await response.json();
        setTokenUsage(result.data);
      })
      .catch((error) => console.error(error));
  }, [selectedRecipe?.id]);

  const fetchTokenUsage = async (history: any) => {
    try {
      const updatedHistory = await Promise.all(
        history.map(async (his: any) => {
          const response = await getTokenUsage(JSON.stringify({ execution_id: his?.id }));
          const result = await response.json();
          return { ...his, tokenUsage: result?.data };
        })
      );

      setRecipeHistory(updatedHistory);
    } catch (error) {
      console.error("Error fetching token usage:", error);
    }
  };

  const FlowHistory = useCallback(() => {
    setLoading(true);
    getRecipeHistory(selectedRecipe?.id)
      .then((response) => {
        const history = Array.isArray(response) ? response : [];
        setRecipeHistory(history);
        fetchTokenUsage(history);
      })
      .catch((error) => {
        console.error("Error fetching recipes:", error);
        setRecipeHistory([]);
      })
      .finally(() => {
        setLoading(false);
      });
  }, [selectedRecipe?.id]);

  useEffect(() => {
    FlowHistory();
  }, [FlowHistory]);

  // useEffect(() => {
  //   if (!selectedHistory && loading) {
  //     const interval = setInterval(() => {
  //       FlowHistory();
  //     }, 5000);

  //     return () => clearInterval(interval);
  //   } else {
  //     FlowHistory();
  //   }
  // }, [loading]);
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

    return `${day}-${month}-${year} , ${hours}:${minutes} ${ampm}`;
  }
  function calculateRunTime(executedAt: string | Date, completedAt: string | Date): string {
    const executedDate = new Date(executedAt);
    let completedDate = new Date(completedAt);

    if (completedAt === null) {
      completedDate = new Date();
    }

    if (isNaN(executedDate.getTime()) || isNaN(completedDate.getTime())) {
      throw new Error("Invalid date");
    }
    const diffMs = completedDate.getTime() - executedDate.getTime();
    const diffSec = diffMs / 1000;
    const diffMin = diffSec / 60;
    const diffHr = diffMin / 60;

    if (diffMs < 1000) {
      return `${diffMs} ms`;
    } else if (diffSec < 60) {
      return `${diffSec.toFixed(2)} sec`;
    } else if (diffMin < 60) {
      return `${diffMin.toFixed(2)} min`;
    } else {
      return `${diffHr.toFixed(2)} hr`;
    }
  }
  const rotationStyle = {
    animation: "spin 1s linear infinite",
    "@keyframes spin": {
      from: { transform: "rotate(0deg)" },
      to: { transform: "rotate(360deg)" }
    }
  };

  return (
    <div>
      <div>
        {/* {selectedHistory ? (
          <HistoryNodeFlow selectedHistory={selectedHistory} setSelectedRecipe={setSelectedHistory} />
        ) : ( */}
        <div className="flex gap-10">
          <div className="w-[80%] p-4">
            <div>
              <Card className="border-2 bg-card border-primary">
                <CardHeader className="flex flex-row items-center justify-between  space-y-0 p-2">
                  <CardTitle className="text-lg font-medium text-primary">Details</CardTitle>
                </CardHeader>
                <Separator />
                <CardContent>
                  <div className="mb-6">
                    <h2 className="text-lg font-bold text-foreground">{selectedRecipe?.name}</h2>
                    <p className="text-muted-foreground">{selectedRecipe?.description}</p>
                  </div>

                  <div className="mb-6">
                    <h3 className="font-semibold text-foreground">Created by</h3>
                    <div className="flex gap-2 items-center">
                      <AvatarIcon width="24" height="24" />
                      <p className="text-muted-foreground">
                        {selectedRecipe?.author.first_name + " " + selectedRecipe?.author.last_name}
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-6">
                    <div>
                      <h3 className="font-semibold text-foreground">Status</h3>
                      <p className="text-green-600 font-semibold">Active</p>
                    </div>
                    <div>
                      <h3 className="font-semibold text-foreground">Created</h3>
                      <p className="text-muted-foreground">{formatDate(selectedRecipe?.created_on)}</p>
                    </div>
                    <div>
                      <h3 className="font-semibold text-foreground">Modified</h3>
                      <p className="text-muted-foreground">{formatDate(selectedRecipe?.modified_on)}</p>
                    </div>
                    <div>
                      <h3 className="font-semibold text-foreground">Trigger</h3>
                      <p className="text-muted-foreground">Manual</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
            {/* Run history */}
            <div>
              <Card className="border-2 border-primary mt-8">
                <CardHeader className="flex flex-row items-center justify-between  space-y-0 p-2">
                  <CardTitle className="text-lg font-medium text-primary">Flow run history</CardTitle>
                  <SymbolIcon
                    width="20"
                    height="20"
                    color="blue"
                    className="font-bold cursor-pointer"
                    style={loading ? rotationStyle : {}}
                    onClick={FlowHistory}
                  />
                </CardHeader>
                <Separator />
                <CardContent className="p-0">
                  <div className="w-full h-[400px] overflow-y-auto">
                    <Table className="table-fixed w-full">
                      <TableHeader>
                        <TableRow>
                          <TableHead className="w-1/3 text-lg text-foreground">Started</TableHead>
                          <TableHead className="w-2/3 text-lg text-foreground">Steps</TableHead>
                          <TableHead className="w-1/5 text-lg text-foreground">Duration</TableHead>
                          <TableHead className="w-1/5 text-lg text-foreground">Tokens Used</TableHead>
                          <TableHead className="w-1/5 text-lg text-foreground">Cost</TableHead>
                          <TableHead className="w-1/4 text-right text-lg text-foreground">Status</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {recipeHistory?.map((recipeData, index) => (
                          <TableRow key={index}>
                            <TableCell
                              className="font-medium underline text-primary cursor-pointer "
                              onClick={() =>
                                router.push(`/recipe/inactive/flowhistory/${selectedRecipe?.id}/${recipeData?.id}`)
                              }
                            >
                              {formatDate(recipeData?.executed_at)}
                            </TableCell>
                            <TableCell>
                              <div className="flex items-center space-x-24">
                                <TooltipProvider>
                                  <div className="flex items-center">
                                    {recipeData?.recipe_data?.nodes?.slice(0, 4)?.map((steps: any, idx: any) => {
                                      return (
                                        <div className="flex items-center" key={idx}>
                                          <Tooltip>
                                            <TooltipTrigger>
                                              <div className="relative inline-block">
                                              <div className="w-10 h-10 border-2 rounded-full flex items-center justify-center">
                                                <ImageWithFallback
                                                  src={steps?.data?.image_url}
                                                  className=" rounded-full object-contain"
                                                  alt={steps?.data?.name}
                                                  fallbackText={steps?.data?.name}
                                                />
                                              </div>
                                                {getStepStatus(recipeData?.stepwise_status, steps?.data?.step) === "success" ? (
                                                  <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-green-500 text-white text-xs font-semibold rounded-full w-4 h-4 flex items-center justify-center">
                                                    <CheckCircledIcon />
                                                  </span>
                                                ) : getStepStatus(recipeData?.stepwise_status, steps?.data?.step) === "interrupted" ? (
                                                  <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-primary text-white text-xs font-semibold rounded-full w-5 h-5 flex items-center justify-center">
                                                    <PlayIcon />
                                                  </span>
                                                ) : getStepStatus(recipeData?.stepwise_status, steps?.data?.step) ? (
                                                  <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-red-500 text-white text-xs font-semibold rounded-full w-4 h-4 flex items-center justify-center">
                                                    <CrossCircledIcon />
                                                  </span>
                                                ) : (
                                                  <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-gray-500 text-white text-xs font-semibold rounded-full w-4 h-4 flex items-center justify-center">
                                                    <MinusCircledIcon />
                                                  </span>
                                                )}
                                              </div>
                                              <TooltipContent className="p-1 bg-gray-400">
                                                <p className="text-sm">{steps?.data?.name}</p>
                                              </TooltipContent>
                                            </TooltipTrigger>
                                          </Tooltip>

                                          {idx < recipeData?.recipe_data?.nodes?.length - 1 && idx < 3 && (
                                            <ArrowRightIcon width="44" height="24" className="text-gray-500" />
                                          )}
                                        </div>
                                      );
                                    })}
                                    {recipeData?.recipe_data?.nodes?.length > 4 && (
                                      <div className="flex items-center">
                                        <div className="w-10 h-10 m-1 rounded-full flex items-center justify-center bg-gray-200 text-gray-800 font-semibold">
                                          +{recipeData?.recipe_data?.nodes?.length - 4}
                                        </div>
                                      </div>
                                    )}
                                  </div>
                                </TooltipProvider>
                              </div>
                            </TableCell>
                            <TableCell className="text-lg font-semibold text-yellow-700">
                              {recipeData?.status === "In Progress" ? (
                                <svg
                                  xmlns="http://www.w3.org/2000/svg"
                                  width="24"
                                  height="24"
                                  viewBox="0 0 24 24"
                                  fill="none"
                                  stroke="currentColor"
                                  strokeWidth="2"
                                  strokeLinecap="round"
                                  strokeLinejoin="round"
                                  className={cn("animate-spin")}
                                >
                                  <path d="M21 12a9 9 0 1 1-6.219-8.56" />
                                </svg>
                              ) : (
                                calculateRunTime(recipeData?.executed_at, recipeData?.completed_at)
                              )}
                            </TableCell>
                            <TableCell>{recipeData?.tokenUsage?.total_tokens}</TableCell>
                            <TableCell>{recipeData?.tokenUsage?.total_cost.toFixed(4)}</TableCell>
                            <TableCell
                              className="text-right font-semibold"
                              style={{
                                color:
                                  recipeData?.status === "Completed"
                                    ? "green"
                                    : recipeData?.status === "In Progress"
                                    ? "orange"
                                    : recipeData?.status === "Interrupted"
                                    ? "blue"
                                    : "red"
                              }}
                            >
                              {recipeData?.status === "Completed"
                                ? "Completed"
                                : recipeData?.status === "In Progress"
                                ? "In Progress"
                                : recipeData?.status === "Interrupted"
                                ? "User Input Required"
                                : "Error in Agent"}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
          <div className="w-[20%] p-4 flex flex-col gap-4">
            <Card className="border-2 border-blue-200">
              <CardHeader className="flex flex-row items-center justify-between  space-y-0 pb-2">
                <CardTitle className="text-lg font-medium text-primary">Total Execution</CardTitle>
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1"
                  className="h-8 w-8 text-muted-foreground "
                >
                  <path d="M22 12h-4l-3 9L9 3l-3 9H2" />
                </svg>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{recipeHistory?.length}</div>
                {/* <p className="text-xs text-muted-foreground">
									
								</p> */}
              </CardContent>
            </Card>
            <Card className="border-2 border-blue-200 ">
              <CardHeader className="flex flex-row items-center justify-between  space-y-0 pb-2">
                <CardTitle className="text-xl font-medium text-primary">Success</CardTitle>
                <CheckCircledIcon width="28" height="28" className="text-green-600" />
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold text-green-600">
                  {recipeHistory.filter((item) => item.status === "Completed").length}
                </div>
                {/* <p className="text-xs text-muted-foreground">
									
								</p> */}
              </CardContent>
            </Card>
            <Card className="border-2 border-blue-200 ">
              <CardHeader className="flex flex-row items-center justify-between  space-y-0 pb-2">
                <CardTitle className="text-xl font-medium text-primary">Failed</CardTitle>
                <CrossCircledIcon width="28" height="28" className="text-red-600" />
              </CardHeader>
              <CardContent>
                <div className="text-3xl font-bold text-red-600">
                  {recipeHistory.filter((item) => item.status === "Failed").length}
                </div>
                {/* <p className="text-xs text-muted-foreground">
									
								</p> */}
              </CardContent>
            </Card>
            <Card className="border-2 border-blue-200">
              <CardHeader className="flex flex-row items-center justify-between  space-y-0 pb-2">
                <CardTitle className="text-lg font-medium text-primary">Total Tokens Used</CardTitle>
                <LucideCoins></LucideCoins>
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{tokenUsage?.total_tokens ?? "NA"}</div>
              </CardContent>
            </Card>
            <Card className="border-2 border-blue-200">
              <CardHeader className="flex flex-row items-center justify-between  space-y-0 pb-2">
                <CardTitle className="text-lg font-medium text-primary">Total Cost</CardTitle>
                <LucideDollarSign />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{tokenUsage?.total_cost?.toFixed(4) ?? "NA"}</div>
              </CardContent>
            </Card>
          </div>
        </div>
        {/* )} */}
      </div>
    </div>
  );
}

export default FlowHistory;
