import React from "react";
import { Skeleton } from "@/components/ui/skeleton";

const CardSkeltetonLoader = () => {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 bg-gray-100">
      {Array.from({ length: 6 }).map((_, index) => (
        <div key={index} className="space-y-4 rounded-lg  shadow-lg p-4 ">
          <Skeleton className="h-[150px] w-full rounded-xl bg-slate-300" />
          <div className="space-y-2">
            <Skeleton className="h-6 w-full  bg-slate-300" />
            <Skeleton className="h-6 w-full  bg-slate-300" />
            <div className="flex justify-center">
              <Skeleton className="h-8 w-44 rounded-xl bg-slate-300" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
};

export default CardSkeltetonLoader;
