"use client";

import { useState, useEffect, useCallback } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

import { SymbolIcon, EyeOpenIcon } from "@radix-ui/react-icons";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { getRecipeHistory } from "@/app/services/recipe";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter
} from "@/components/ui/dialog";

import { cn } from "@/lib/utils";
// import HistoryNodeFlow from "../../component/history/historyNodeFlow";

const RecipeFilterHistory = ({ isApplied, handleRecipeClicked }: any) => {
  const [recipeHistory, setRecipeHistory] = useState<any[]>([]);
  // const [selectedHistory, setSelectedHistory] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showParamDialog, setShowParamDialog] = useState(false);
  const [selectedNodeParams, setSelectedNodeParams] = useState<any[]>([]);
  const pathSegments = window.location.pathname.split("/");
  const recipeId = pathSegments[pathSegments.length - 1];

  const FlowHistory = useCallback(() => {
    setLoading(true);
    getRecipeHistory(recipeId)
      .then((response) => {
        const history = Array.isArray(response) ? response : [];
        setRecipeHistory(history);
      })
      .catch((error) => {
        console.error("Error fetching recipes:", error);
        setRecipeHistory([]);
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    FlowHistory();
    // const intervalId = setInterval(() => {
    //   FlowHistory();
    // }, 5000);

    // return () => clearInterval(intervalId);
  }, [FlowHistory, isApplied]);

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

  const handleEyeIconClick = (recipeData: any) => {
    // Define the fields to include
    const includeField = [
      "must_have_skills",
      "good_to_have_skills",
      "years_of_experience",
      "specific_tool_knowledge",
      "certs_awards"
    ];

    // Extract and filter input parameters from all nodes
    const allParams: any[] = [];
    const processedParams = new Set(); // Track processed parameter names to avoid duplicates

    if (recipeData?.recipe_data?.nodes) {
      recipeData.recipe_data.nodes.forEach((node: any) => {
        if (node.data && node.data.input_params && Array.isArray(node.data.input_params)) {
          // Get parameters that either match the include list OR are slider type (except token-related)
          node.data.input_params.forEach((param: any) => {
            if (
              // Don't add if we already processed this parameter name
              !processedParams.has(param.name) &&
              // Include if it's in our includeField list OR it's a slider (but not token related)
              (includeField.includes(param.name) ||
                (param.field_type === "slider" && !param.name.toLowerCase().includes("token")))
            ) {
              allParams.push(param);
              processedParams.add(param.name); // Mark this parameter name as processed
            }
          });
        }
      });
    }
    setSelectedNodeParams(allParams);
    setShowParamDialog(true);
  };

  return (
    <div>
      <div>
        <div className="flex gap-10">
          <div>
            {/* Run history */}
            <div>
              <Card>
                <CardHeader className="flex flex-row items-center justify-between  space-y-0 p-2">
                  <CardTitle className="text-lg font-medium text-primary">Search History</CardTitle>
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
                  <div className="w-full min-h-[70vh] overflow-y-auto">
                    <Table className="table-fixed w-full">
                      <TableHeader>
                        <TableRow>
                          <TableHead className="w-1/3 text-lg text-foreground">Started</TableHead>
                          <TableHead className="w-1/3 text-lg text-foreground">JD Name</TableHead>
                          <TableHead className="w-1/5 text-lg text-foreground">Duration</TableHead>
                          <TableHead className="w-1/5 text-lg text-foreground">Search Criteria</TableHead>
                          <TableHead className="w-1/4 text-right text-lg text-foreground">Status</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {recipeHistory?.map((recipeData, index) => (
                          <TableRow key={index}>
                            <TableCell
                              className="font-medium underline text-primary cursor-pointer "
                              onClick={() => handleRecipeClicked(recipeData?.id, "4")}
                            >
                              {formatDate(recipeData?.executed_at)}
                            </TableCell>
                            <TableCell className=" font-semibold text-muted-foreground">
                              {recipeData?.recipe_data?.jd || "N/A"}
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
                            <TableCell className="text-center">
                              <EyeOpenIcon
                                className="mx-auto cursor-pointer hover:text-primary"
                                width="20"
                                height="20"
                                onClick={() => handleEyeIconClick(recipeData)}
                              />
                            </TableCell>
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
        </div>
      </div>

      {/* Parameters Dialog */}
      <Dialog open={showParamDialog} onOpenChange={setShowParamDialog}>
        <DialogContent className="max-w-3xl max-h-[80vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-xl">AgentFlow Parameters</DialogTitle>
            <DialogDescription>All input parameters used in this recipe</DialogDescription>
          </DialogHeader>

          <div className="mt-4">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-1/3 font-bold">Parameter</TableHead>
                  <TableHead className="w-2/3 font-bold">Value</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {selectedNodeParams.map((param, index) => (
                  <TableRow key={index}>
                    <TableCell className="font-semibold">{param.title}</TableCell>
                    <TableCell className="font-mono text-sm break-all">
                      {param.field_type === "password" ? "••••••••" : param.input}
                    </TableCell>
                  </TableRow>
                ))}
                {selectedNodeParams.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={2} className="text-center py-4">
                      No parameters available
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>

          <DialogFooter>
            <Button onClick={() => setShowParamDialog(false)}>Close</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default RecipeFilterHistory;
