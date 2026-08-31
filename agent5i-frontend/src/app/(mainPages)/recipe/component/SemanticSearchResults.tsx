"use client";

import React from "react";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Cross2Icon,
} from "@radix-ui/react-icons";
import { cn } from "@/lib/utils";
import { useRouter } from "next/navigation";

interface SemanticSearchResult {
  id: number;
  recipe_id: number;
  recipe_name: string;
  executed_at: string;
  completed_at: string | null;
  status: string;
  score?: number;
}

interface SemanticSearchResultsProps {
  results: SemanticSearchResult[];
  loading: boolean;
  query: string;
  onClose: () => void;
}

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

function calculateRunTime(executedAt: string, completedAt: string | null): string {
  const executedDate = new Date(executedAt);
  const completedDate = completedAt ? new Date(completedAt) : new Date();
  if (isNaN(executedDate.getTime()) || isNaN(completedDate.getTime())) return "N/A";
  const diffMs = completedDate.getTime() - executedDate.getTime();
  const diffSec = diffMs / 1000;
  const diffMin = diffSec / 60;
  const diffHr = diffMin / 60;
  if (diffMs < 1000) return `${diffMs} ms`;
  if (diffSec < 60) return `${diffSec.toFixed(2)} sec`;
  if (diffMin < 60) return `${diffMin.toFixed(2)} min`;
  return `${diffHr.toFixed(2)} hr`;
}

function getStatusColor(status: string) {
  switch (status) {
    case "Completed":
      return "text-green-600";
    case "In Progress":
      return "text-orange-500";
    case "Interrupted":
      return "text-blue-600";
    default:
      return "text-red-600";
  }
}

function getStatusLabel(status: string) {
  switch (status) {
    case "Completed":
      return "Completed";
    case "In Progress":
      return "In Progress";
    case "Interrupted":
      return "User Input Required";
    default:
      return "Error in Agent";
  }
}

const SemanticSearchResults = ({
  results,
  loading,
  query,
  onClose,
}: SemanticSearchResultsProps) => {
  const router = useRouter();

  if (loading) {
    return (
      <div className="border-2 border-primary rounded-lg p-4 mt-2 bg-card">
        <div className="flex justify-between items-center mb-3">
          <h3 className="text-primary font-semibold text-md">
            Searching executions for &quot;{query}&quot;...
          </h3>
          <Cross2Icon
            className="cursor-pointer text-muted-foreground hover:text-foreground"
            width={18}
            height={18}
            onClick={onClose}
          />
        </div>
        <div className="flex justify-center items-center h-32">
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
            className={cn("animate-spin text-primary")}
          >
            <path d="M21 12a9 9 0 1 1-6.219-8.56" />
          </svg>
        </div>
      </div>
    );
  }

  return (
    <div className="border-2 border-primary rounded-lg p-4 mt-2 bg-card">
      <div className="flex justify-between items-center mb-3">
        <h3 className="text-primary font-semibold text-md">
          Search results for &quot;{query}&quot; ({results.length} found)
        </h3>
        <Cross2Icon
          className="cursor-pointer text-muted-foreground hover:text-foreground"
          width={18}
          height={18}
          onClick={onClose}
        />
      </div>

      {results.length === 0 ? (
        <p className="text-center text-muted-foreground py-8">
          No executions found matching your search.
        </p>
      ) : (
        <div className="max-h-[400px] overflow-y-auto">
          <Table className="table-fixed w-full">
            <TableHeader>
              <TableRow>
                <TableHead className="w-1/4 text-foreground">Orchestrator Name</TableHead>
                <TableHead className="w-1/4 text-foreground">Executed At</TableHead>
                <TableHead className="w-1/6 text-foreground">Duration</TableHead>
                <TableHead className="w-1/6 text-foreground text-right">Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {results.map((result) => (
                <TableRow key={result.id} className="cursor-pointer hover:bg-muted/50">
                  <TableCell className="font-medium text-primary">
                    {result.recipe_name}
                  </TableCell>
                  <TableCell
                    className="underline text-primary cursor-pointer"
                    onClick={() =>
                      router.push(
                        `/recipe/inactive/flowhistory/${result.recipe_id}/${result.id}`
                      )
                    }
                  >
                    {formatDate(result.executed_at)}
                  </TableCell>
                  <TableCell className="text-yellow-700 font-semibold">
                    {result.status === "In Progress" ? (
                      <svg
                        xmlns="http://www.w3.org/2000/svg"
                        width="20"
                        height="20"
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
                      calculateRunTime(result.executed_at, result.completed_at)
                    )}
                  </TableCell>
                  <TableCell
                    className={cn("text-right font-semibold", getStatusColor(result.status))}
                  >
                    {getStatusLabel(result.status)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
};

export default SemanticSearchResults;
