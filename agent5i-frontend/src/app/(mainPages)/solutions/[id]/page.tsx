"use client";

import React, { useEffect, useState } from "react";
import { getHrJDLIST } from "@/app/services/dashboard";
import { exicutePartialRecipe, getStepwiseOutput } from "@/app/services/recipe";
import { getSolutionInput } from "@/app/services/solutions";
import { listUserFiles } from "@/app/services/userFiles";
import { vaultFilePathsFromList, mergeFileNameDropdownValues } from "@/lib/vaultFileInput";
import { useToast } from "@/hooks/use-toast";
import ConfigurationPanel from "../components/ConfigurationPanel";
import ResultsPanel from "../components/ResultsPanel";
import LoadingSpinner from "../components/LoadingSpinner";

// Import new components

const Page = () => {
  const { toast } = useToast();
  const [renderData, setRenderData] = useState<any>(null);
  const [selectedSpecialInput, setSelectedSpecialInput] = useState<string | null>(null);
  const includeField = [
    "must_have_skills",
    "good_to_have_skills",
    "years_of_experience",
    "specific_tool_knowledge",
    "certs_awards"
  ];

  // Improved recipeId extraction logic
  const [recipeId, setRecipeId] = useState<string | null>(null);

  useEffect(() => {
    // Extract ID from URL using a more robust method
    const path = window.location.pathname;
    const match = path.match(/\/solutions\/(\d+)$/);
    if (match && match[1]) {
      setRecipeId(match[1]);
    } else {
      console.error("Could not extract valid ID from URL:", path);
      // Optional: Display error toast
      toast({
        title: "Error",
        description: "Invalid solution ID in URL",
        variant: "destructive",
        duration: 3000
      });
    }
  }, []);

  // Fetch solution input data when component mounts; merge vault file dropdowns once in the same flow
  // (never tie listUserFiles to renderData — that refires on every input change and hits Azure repeatedly).
  useEffect(() => {
    const fetchSolutionInput = async () => {
      try {
        if (recipeId) {
          const data = await getSolutionInput(recipeId);
          if (data) {
            const workflow = JSON.parse(JSON.stringify(data[0]?.workflow));
            try {
              const files = await listUserFiles();
              const paths = vaultFilePathsFromList(files);
              if (workflow?.nodes) {
                for (const node of workflow.nodes) {
                  if (!node.data?.input_params) continue;
                  const merged = mergeFileNameDropdownValues(node.data.input_params, paths);
                  if (merged !== node.data.input_params) {
                    node.data.input_params = merged;
                  }
                }
              }
            } catch {
              /* KB / user-files optional */
            }
            setRenderData(workflow);
          } else {
            // Fallback to default if the API doesn't return valid data
            console.warn("API returned invalid data, using fallback");
          }
        }
      } catch (error) {
        console.error("Error fetching solution input:", error);
      }
    };

    if (recipeId) {
      fetchSolutionInput();
    }
  }, [recipeId]);

  const [specialInputs, setSpecialInputs] = useState([] as any[]);
  const [isApplied, setIsApplied] = useState(false);
  const [candidateTableData, setCandidateTableData] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isDataLoaded, setIsDataLoaded] = useState(false);

  const handleInputChange = (nodeId: string, paramName: string, value: any) => {
    setRenderData((prevData: any) => {
      const newData = JSON.parse(JSON.stringify(prevData));

      // Update all parameters with the same name across all nodes
      newData.nodes.forEach((node: any) => {
        if (node.data.input_params) {
          const params = node.data.input_params.filter((p: any) => p.name === paramName);
          params.forEach((param: any) => {
            // Use input property instead of value
            param.input = value;
          });
        }
      });

      return newData;
    });
  };

  const [weightages, setWeightages] = useState({
    goodToHave: 0,
    mustHave: 0,
    experience: 0,
    tool: 0,
    certifications: 0
  });

  useEffect(() => {
    if (renderData?.nodes) {
      const newWeightages = { ...weightages };

      renderData.nodes.forEach((node: any) => {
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
  }, [renderData]);

  // Handle Apply button click
  const handleApplyClick = async () => {
    const totalWeightage = Object.values(weightages).reduce((sum, value) => sum + value, 0);
    setIsDataLoaded(false);

    if (totalWeightage > 100) {
      toast({
        title: "Weightage Error",
        description: "Total weightage cannot exceed 100. Current total is: " + totalWeightage,
        variant: "destructive",
        duration: 5000
      });
      return;
    }

    const modifiedRenderData = JSON.parse(JSON.stringify(renderData));

    const fetchNode = modifiedRenderData.nodes.find((node: any) => node.data && node.data.name === "FetchFromDbTool");

    if (fetchNode) {
      // Find the query parameter
      const queryParam = fetchNode.data.input_params.find((param: any) => param.name === "query");

      // Find the must_have_skills parameter from any node
      let mustHaveSkills = "";
      modifiedRenderData.nodes.forEach((node: any) => {
        if (node.data && node.data.input_params) {
          const skillsParam = node.data.input_params.find((param: any) => param.name === "must_have_skills");
          if (skillsParam && skillsParam.input) {
            mustHaveSkills = skillsParam.input;
          }
        }
      });

      if (queryParam && mustHaveSkills) {
        let baseQuery = queryParam.input.trim();
        if (baseQuery.endsWith(";")) {
          baseQuery = baseQuery.slice(0, -1);
        }
        const skills = mustHaveSkills
          .split(",")
          .map((skill) => skill.trim())
          .filter(Boolean);
        // Add conditions for each skill
        if (skills.length > 0) {
          const conditions = skills
            .map((skill) => `\n  OR array_to_string(technical_skills, ',') ~* '${skill.replace(/'/g, "''")}'`)
            .join("");

          queryParam.input = `${baseQuery}${conditions};`;
        }
      }
    }

    const renderDataWithRecipe = {
      ...modifiedRenderData,
      recipe: recipeId // This will now use the properly extracted ID
    };

    // Validate recipeId before sending
    if (!recipeId) {
      toast({
        title: "Error",
        description: "Missing recipe ID. Cannot execute.",
        variant: "destructive",
        duration: 3000
      });
      return;
    }

    const payload = JSON.stringify(renderDataWithRecipe);

    setIsApplied(true);

    try {
      setIsApplied(!isApplied);
      const response = await exicutePartialRecipe(payload);
      const result = await response.json();

      if (response.ok) {
        // Process the result data
        console.log("Result data:", result);
      } else {
        toast({
          title: "Failed to Execute",
          description: "There was an error while executing the recipe.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      console.error("Error executing recipe:", error);
      toast({
        title: "Execution Failed",
        description: "There was an error while executing the recipe.",
        variant: "destructive",
        duration: 2000
      });
    }
  };

  const handleFetchSpecialInputs = async () => {
    try {
      const response = await getHrJDLIST();

      if (!response.ok) {
        throw new Error(`Failed to fetch JD list: ${response.status}`);
      }

      const data = await response.json();
      setSpecialInputs(data);

      // Clear selection when fetching new data
      setSelectedSpecialInput(null);
    } catch (error) {
      console.error("Error fetching JD list:", error);
    }
  };

  // Fetch special inputs when component mounts
  useEffect(() => {
    handleFetchSpecialInputs();
  }, []);

  async function fetchCandidateData(historyId: string, step: string) {
    try {
      setIsLoading(true);
      const response = await getStepwiseOutput(historyId, step);
      if (response && response.result) {
        try {
          const parsedData = JSON.parse(response?.result);
          setCandidateTableData(parsedData);
          setIsDataLoaded(true);
        } catch (error) {
          console.error("Error parsing JSON data:", error);
          setCandidateTableData(response.result);
        }
      }
    } catch (error) {
      console.error("Error fetching candidate data:", error);
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="flex flex-col h-full">
      {renderData ? (
        <div className="flex flex-row h-full">
          {/* Left side - Configuration Panel */}
          <ConfigurationPanel
            renderData={renderData}
            specialInputs={specialInputs}
            selectedSpecialInput={selectedSpecialInput}
            setSelectedSpecialInput={setSelectedSpecialInput}
            setRenderData={setRenderData}
            handleApplyClick={handleApplyClick}
            isLoading={isLoading}
            includeField={includeField}
            handleInputChange={handleInputChange}
          />

          {/* Right side - Results Panel */}
          <ResultsPanel
            isLoading={isLoading}
            candidateTableData={candidateTableData}
            isDataLoaded={isDataLoaded}
            setIsDataLoaded={setIsDataLoaded}
            renderData={renderData}
            isApplied={isApplied}
            fetchCandidateData={fetchCandidateData}
          />
        </div>
      ) : (
        <LoadingSpinner message="Loading configuration..." />
      )}
    </div>
  );
};

export default Page;
