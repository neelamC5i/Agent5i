import React from "react";
import { Button } from "@/components/ui/button";
import { Loader2, ArrowBigLeftDash } from "lucide-react";
import CandidateTable from "@/app/(mainPages)/solutions/components/candidatetable";
import RecipeFilterHistory from "@/app/(mainPages)/solutions/components/racipeFilterHistory";

interface ResultsPanelProps {
  isLoading: boolean;
  candidateTableData: any[];
  isDataLoaded: boolean;
  setIsDataLoaded: (value: boolean) => void;
  renderData: any;
  isApplied: boolean;
  fetchCandidateData: (historyId: string, step: string) => void;
}

const ResultsPanel: React.FC<ResultsPanelProps> = ({
  isLoading,
  candidateTableData,
  isDataLoaded,
  setIsDataLoaded,
  renderData,
  isApplied,
  fetchCandidateData
}) => {
  return (
    <div className="w-[70%] p-4 h-full overflow-y-auto flex flex-col">
      <h2 className="text-lg font-semibold mb-4">Candidate Results</h2>
      {isLoading ? (
        <div className="flex items-center justify-center flex-grow border rounded-lg bg-gray-50">
          <Loader2 className="h-12 w-12 animate-spin text-primary" />
          <p className="ml-2 text-gray-500">Processing candidates...</p>
        </div>
      ) : candidateTableData?.length > 0 && isDataLoaded ? (
        <div className="flex-grow">
          <Button variant="outline" className="rounded-lg h-8 w-24" onClick={() => setIsDataLoaded(false)}>
            <ArrowBigLeftDash />
            Back
          </Button>
          <CandidateTable
            allInputs={renderData}
            data={{
              evaluations: candidateTableData
            }}
          />
        </div>
      ) : (
        <div className="flex items-center justify-center flex-grow">
          <RecipeFilterHistory isApplied={isApplied} handleRecipeClicked={fetchCandidateData} />
        </div>
      )}
    </div>
  );
};

export default ResultsPanel;
