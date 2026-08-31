"use client";

import * as React from "react";
import { Button } from "@/components/ui/button";
import { Download } from "lucide-react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Checkbox } from "@/components/ui/checkbox";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";

export function CandidateTable({ data, allInputs }: any) {
  const [selectedCandidates, setSelectedCandidates] = React.useState<string[]>([]);
  const [openModal, setOpenModal] = React.useState<string | null>(null);

  const handleSelectAll = (checked: boolean) => {
    if (checked) {
      setSelectedCandidates(data.evaluations.map((candidate: any) => candidate["candidateName"]));
    } else {
      setSelectedCandidates([]);
    }
  };

  const handleSelectCandidate = (checked: boolean, candidateName: string) => {
    if (checked) {
      setSelectedCandidates((prev) => [...prev, candidateName]);
    } else {
      setSelectedCandidates((prev) => prev.filter((name) => name !== candidateName));
    }
  };

  const isAllSelected = data.evaluations.length > 0 && selectedCandidates.length === data.evaluations.length;

  const handleOpenModal = (candidateName: string) => {
    setOpenModal(candidateName);
  };

  const handleCloseModal = () => {
    setOpenModal(null);
  };

  const [weightages, setWeightages] = React.useState({
    goodToHave: 0,
    mustHave: 0,
    experience: 0,
    tool: 0,
    certifications: 0
  });

  React.useEffect(() => {
    if (allInputs?.nodes) {
      const newWeightages = { ...weightages };

      allInputs.nodes.forEach((node: any) => {
        node.data.input_params?.forEach((param: any) => {
          if (param.field_type === "slider") {
            switch (param.name) {
              case "good_skill_weight":
                newWeightages.goodToHave = parseInt(param.input);
                break;
              case "must_skill_weight":
                newWeightages.mustHave = parseInt(param.input);
                break;
              case "exp_weight":
                newWeightages.experience = parseInt(param.input);
                break;
              case "tool_weight":
                newWeightages.tool = parseInt(param.input);
                break;
              case "certs_awards_weight":
                newWeightages.certifications = parseInt(param.input);
                break;
            }
          }
        });
      });

      setWeightages(newWeightages);
    }
  }, [allInputs]);

  const calculateOverallScore = (candidate: any, weightages: any) => {
    const goodToHaveScore = parseFloat(candidate["goodToHaveSkillScore"]) || 0;
    const mustHaveScore = parseFloat(candidate["mustHaveSkillScore"]) || 0;
    const experienceScore = parseFloat(candidate["experienceScore"]) || 0;
    const toolScore = parseFloat(candidate["toolScore"]) || 0;
    const certificationsScore = parseFloat(candidate["certifications/awardsScore"]) || 0;

    const weightedScore =
      (goodToHaveScore * weightages.goodToHave) / 100 +
      (mustHaveScore * weightages.mustHave) / 100 +
      (experienceScore * weightages.experience) / 100 +
      (toolScore * weightages.tool) / 100 +
      (certificationsScore * weightages.certifications) / 100;

    return weightedScore.toFixed(1).replace(/\.0$/, "");
  };

  const renderCandidateDetails = (candidate: any) => {
    // Calculate normalized scores out of 10

    return (
      <div className="flex items-center space-x-4 w-full">
        <Avatar className="h-12 w-12">
          <AvatarFallback
            style={{
              backgroundColor: ["#E9D5FF", "#BFDBFE", "#BBF7D0", "#FED7AA", "#FEE2E2"][
                candidate["candidateName"].charCodeAt(0) % 4
              ],
              color: ["#7E22CE", "#1D4ED8", "#15803D", "#C2410C", "#B91C1C"][
                candidate["candidateName"].charCodeAt(0) % 3
              ]
            }}
          >
            {candidate["candidateName"].substring(0, 2).toUpperCase()}
          </AvatarFallback>
        </Avatar>
        <div>
          <h3 className="font-semibold">{candidate["candidateName"].toUpperCase()}</h3>
          <div className="mt-2">
            <Badge variant="secondary" className="mr-1 mb-1 text-muted-foreground">
              Good to have skill : {candidate["goodToHaveSkillScore"]}/10
            </Badge>
            <Badge variant="secondary" className="mr-1 mb-1 text-muted-foreground">
              Must have Skill: {candidate["mustHaveSkillScore"]}/10
            </Badge>
            <Badge variant="secondary" className="mr-1 mb-1 text-muted-foreground">
              Tool knowledge : {candidate["toolScore"]}/10
            </Badge>
            <Badge variant="secondary" className="mr-1 mb-1 text-muted-foreground">
              Years of experience : {candidate["experienceScore"]}/10
            </Badge>
            <Badge variant="secondary" className="mr-1 mb-1 text-muted-foreground">
              Certificate/Award : {candidate["certifications/awardsScore"]}/10
            </Badge>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="rounded-md border">
      {/* Top Actions */}
      <div className="flex justify-between items-center p-4">
        <div className="text-sm text-muted-foreground">{selectedCandidates.length} user(s) selected</div>
        <div className="space-x-2">
          <Button disabled={selectedCandidates.length === 0}>Send email</Button>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto max-h-[700px] overflow-y-auto">
        <Table className="table-fixed border">
          <TableHeader className="bg-primary-foreground border-2 sticky top-0 z-20">
            <TableRow>
              <TableHead className="w-[5%] sticky left-0 z-30">
                <Checkbox
                  checked={isAllSelected}
                  onCheckedChange={handleSelectAll}
                  aria-label="Select all candidates"
                  className="text-primary-foreground"
                />
              </TableHead>
              <TableHead className="text-center text-lg font-semibold sticky left-[60px] z-20 text-primary w-[55%]">
                Candidate
              </TableHead>
              <TableHead className="text-center text-lg font-semibold text-primary w-[13%]">CV</TableHead>
              <TableHead className="text-center text-lg font-semibold text-primary w-[13%]">Overall Score</TableHead>
              <TableHead className="text-center text-lg font-semibold text-primary w-[13%]">Action</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {[...data.evaluations]
              .sort((a, b) => {
                const scoreA = parseFloat(calculateOverallScore(a, weightages));
                const scoreB = parseFloat(calculateOverallScore(b, weightages));
                return scoreB - scoreA; // Sort in descending order
              })
              .map((candidate: any) => (
                <TableRow
                  key={candidate["candidateName"]}
                  className={selectedCandidates.includes(candidate["candidateName"]) ? "bg-muted" : ""}
                >
                  <TableCell className="sticky left-0 z-10 bg-inherit w-[5%]">
                    <Checkbox
                      checked={selectedCandidates.includes(candidate["candidateName"])}
                      onCheckedChange={(checked) => handleSelectCandidate(!!checked, candidate["candidateName"])}
                      aria-label={`Select ${candidate["candidateName"]}`}
                    />
                  </TableCell>
                  <TableCell className="font-medium sticky left-[60px] z-10 bg-inherit w-[60%]">
                    {renderCandidateDetails(candidate)}
                  </TableCell>
                  <TableCell className="text-center w-[12%]">
                    <a href={candidate["cvDownloadLink"]} target="_blank" rel="noopener noreferrer">
                      <Button variant="outline" size="sm" className="rounded-lg">
                        <Download className="h-4 w-4 mr-2" />
                        Download CV
                      </Button>
                    </a>
                  </TableCell>
                  <TableCell className="text-center w-[12%]">
                    <div className="flex items-center justify-center">
                      <span>
                        {calculateOverallScore(candidate, weightages)}
                        /10
                      </span>
                    </div>
                  </TableCell>
                  <TableCell className="text-center w-[12%]">
                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger asChild>
                          <Button variant="ghost" onClick={() => handleOpenModal(candidate["candidateName"])}>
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
                              className="lucide lucide-eye"
                            >
                              <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
                              <circle cx="12" cy="12" r="3" />
                            </svg>
                          </Button>
                        </TooltipTrigger>
                        <TooltipContent>View Explanation</TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                  </TableCell>
                </TableRow>
              ))}
          </TableBody>
        </Table>
      </div>
      {/* Modal */}
      <Dialog open={!!openModal} onOpenChange={handleCloseModal}>
        <DialogContent className="sm:max-w-[900px] max-h-[82vh] overflow-y-auto">
          <DialogHeader className="border-b pb-4">
            <DialogTitle className="text-xl font-bold">Candidate Evaluation</DialogTitle>
            <DialogDescription>Detailed assessment and justification for each score category</DialogDescription>
          </DialogHeader>
          {data.evaluations
            .filter((candidate: any) => candidate["candidateName"] === openModal)
            .map((candidate: any) => (
              <div key={candidate["candidateName"]} className="space-y-4 py-4">
                <div className="grid grid-cols-[auto_1fr] gap-4 items-center">
                  <Avatar className="h-16 w-16">
                    <AvatarFallback
                      style={{
                        backgroundColor: `hsl(${Math.random() * 360}, 70%, 80%)`,
                        color: `hsl(${Math.random() * 360}, 80%, 30%)`
                      }}
                    >
                      {candidate["candidateName"].substring(0, 2).toUpperCase()}
                    </AvatarFallback>
                  </Avatar>
                  <div>
                    <h2 className="text-lg font-semibold">{candidate["candidateName"].toUpperCase()}</h2>
                    <div className="flex items-center">
                      <span className="mr-2">Overall Rating:</span>
                    </div>
                  </div>
                </div>

                <div className="space-y-6">
                  <div className="bg-muted p-4 rounded-lg shadow-sm border-l-4 border-primary">
                    <h3 className="text-primary font-medium mb-2 flex items-center">
                      <span className="bg-primary text-primary-foreground w-8 h-8 rounded-full flex items-center justify-center mr-2">
                        1
                      </span>
                      Skills Assessment
                    </h3>
                    <div className="flex items-center mb-2">
                      <span className="font-semibold mr-2">Score:</span>
                      <Badge variant="outline" className="text-sm text-muted-foreground">
                        {candidate["goodToHaveSkillScore"]}/10
                      </Badge>
                    </div>
                    <div>
                      <p className="text-sm text-muted-foreground">{candidate["goodToHaveSkillJustification"]}</p>
                    </div>
                  </div>
                </div>
                <div className="bg-primary/5 p-4 rounded-lg shadow-sm border-l-4 border-primary">
                  <h3 className="text-primary font-medium mb-2 flex items-center">
                    <span className="bg-primary text-primary-foreground w-8 h-8 rounded-full flex items-center justify-center mr-2">
                      2
                    </span>
                    Must have skill Assessment
                  </h3>
                  <div className="flex items-center mb-2">
                    <span className="font-semibold mr-2">Score:</span>
                    <Badge variant="outline" className="text-sm text-muted-foreground">
                      {candidate["mustHaveSkillScore"]}/10
                    </Badge>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">{candidate["mustHaveSkillJustification"]}</p>
                  </div>
                </div>
                <div className="space-y-6">
                  <div className="bg-muted p-4 rounded-lg shadow-sm border-l-4 border-primary">
                    <h3 className="text-primary font-medium mb-2 flex items-center">
                      <span className="bg-primary text-primary-foreground w-8 h-8 rounded-full flex items-center justify-center mr-2">
                        3
                      </span>
                      Experience Assessment
                    </h3>
                    <div className="flex items-center mb-2">
                      <span className="font-semibold mr-2">Score:</span>
                      <Badge variant="outline" className="text-sm text-muted-foreground">
                        {candidate["experienceScore"]}/10
                      </Badge>
                    </div>
                    <div>
                      <p className="text-sm text-muted-foreground">{candidate["experienceJustification"]}</p>
                    </div>
                  </div>
                </div>

                <div className="bg-muted p-4 rounded-lg shadow-sm border-l-4 border-primary">
                  <h3 className="text-primary font-medium mb-2 flex items-center">
                    <span className="bg-primary text-primary-foreground w-8 h-8 rounded-full flex items-center justify-center mr-2">
                      4
                    </span>
                    Tool Proficiency
                  </h3>
                  <div className="flex items-center mb-2">
                    <span className="font-semibold mr-2">Score:</span>
                    <Badge variant="outline" className="text-sm text-muted-foreground">
                      {candidate["toolScore"]}/10
                    </Badge>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">{candidate["toolJustification"]}</p>
                  </div>
                </div>

                <div className="bg-primary/5 p-4 rounded-lg shadow-sm border-l-4 border-primary">
                  <h3 className="text-primary font-medium mb-2 flex items-center">
                    <span className="bg-primary text-primary-foreground w-8 h-8 rounded-full flex items-center justify-center mr-2">
                      5
                    </span>
                    Certificates and awards Assessment
                  </h3>
                  <div className="flex items-center mb-2">
                    <span className="font-semibold mr-2">Score:</span>
                    <Badge variant="outline" className="text-sm text-muted-foreground">
                      {candidate["certifications/awardsScore"]}/10
                    </Badge>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">{candidate["certification/awardsJustification"]}</p>
                  </div>
                </div>

                <div className="bg-primary/5 p-4 rounded-lg shadow-sm border-l-4 border-primary">
                  <h3 className="text-primary font-medium mb-2 flex items-center">
                    <span className="bg-primary text-primary-foreground w-8 h-8 rounded-full flex items-center justify-center mr-2">
                      6
                    </span>
                    Overall Assessment
                  </h3>
                  <div className="flex items-center mb-2">
                    <span className="font-semibold mr-2">Score:</span>
                    <Badge variant="outline" className="text-sm text-muted-foreground">
                      {calculateOverallScore(candidate, weightages)}/10
                    </Badge>
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">{candidate["overallJustification"]}</p>
                  </div>
                </div>
              </div>
            ))}
          <DialogFooter className="border-t pt-4 mt-2">
            <Button type="button" onClick={handleCloseModal} className="w-full sm:w-auto">
              Close
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default CandidateTable;
