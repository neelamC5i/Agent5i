import React from "react";
import { Skeleton } from "@/components/ui/skeleton";

const TableSkeletonLoader = () => {
  return (
    <div className="space-y-8">
      {/* Table Header */}
      <div className="flex space-x-4">
        <Skeleton className="h-10 w-1/4 rounded-xl bg-slate-300" />
        <Skeleton className="h-10 w-1/4 rounded-xl bg-slate-300" />
        <Skeleton className="h-10 w-1/4 rounded-xl bg-slate-300" />
        <Skeleton className="h-10 w-1/4 rounded-xl bg-slate-300" />
      </div>

      {/* Table Rows */}
      <div className="space-y-4">
        {Array.from({ length: 6 }).map((_, index) => (
          <div key={index} className="flex space-x-8 ">
            <Skeleton className="h-10 w-1/4 rounded-xl bg-slate-300" />
            <Skeleton className="h-10 w-1/4 rounded-xl bg-slate-300" />
            <Skeleton className="h-10 w-1/4 rounded-xl bg-slate-300" />
            <Skeleton className="h-10 w-1/4 rounded-xl bg-slate-300" />
          </div>
        ))}
      </div>
    </div>
  );
};

export default TableSkeletonLoader;
