"use client";
import { useEffect, useState } from "react";
import { RecipeList } from "../../../../../../../types/recipe";
import { getRecipe } from "@/app/services/recipe";
import FlowHistory from "../../../inactive/flowhistory/flowHistory";

const Page = ({ params }: { params: { id: string } }) => {
  const [selectedRecipe, setSelectedRecipe] = useState<RecipeList | null>(null);
  useEffect(() => {
    getRecipe("active")
      .then((response) => {
        if (Array.isArray(response)) {
          const currentRecipe = response.filter((item) => item.id === parseInt(params?.id));
          setSelectedRecipe(currentRecipe[0]);
        }
      })
      .catch((error) => {
        console.error("Error fetching recipes:", error);
      });
  }, []);
  return <div>{selectedRecipe && <FlowHistory selectedRecipe={selectedRecipe} />}</div>;
};
export default Page;
