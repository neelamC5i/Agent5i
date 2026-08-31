import React from "react";
import { Button } from "@/components/ui/button";

interface PaginationProps {
  currentPage: number;
  hasNextPage: boolean;
  loading: boolean;
  onPreviousPage: () => void;
  onNextPage: () => void;
}

export const Pagination: React.FC<PaginationProps> = ({
  currentPage,
  hasNextPage,
  loading,
  onPreviousPage,
  onNextPage
}) => {
  return (
    <div className="flex items-center justify-center gap-4 mt-6">
      <Button
        variant="outline"
        disabled={currentPage === 1 || loading}
        onClick={onPreviousPage}
      >
        Previous
      </Button>
      <div className="px-4 py-2 text-sm text-muted-foreground">
        Page {currentPage}
      </div>
      <Button
        variant="outline"
        disabled={!hasNextPage || loading}
        onClick={onNextPage}
      >
        Next
      </Button>
    </div>
  );
};