"use client";

import React, { useEffect, useState } from "react";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle
} from "@/components/ui/card";
import { ToolList } from "../../../../types/tools";
import { getTools } from "@/app/services/tools";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Cross2Icon, MagnifyingGlassIcon } from "@radix-ui/react-icons";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import CreateCustomTool from "./createCustomTool";

type ImageFailures = {
  [key: string]: boolean;
};

const Page = () => {
  const [toolsList, setToolsList] = useState<ToolList[]>([]);
  const [filteredToolList, setFilteredToolList] = useState<ToolList[]>([]);
  const [serachText, setSearchText] = useState("");
  const [crossState, setCrossState] = useState(false);
  const [imageFailures, setImageFailures] = useState<ImageFailures>({});

  const serachRecipe = () => {
    const filterSerachData = toolsList.filter((tool) =>
      tool.name.toLowerCase().includes(serachText.toLowerCase())
    );
    setFilteredToolList(filterSerachData);
  };

  const handleSearchText = (e: any) => {
    setSearchText(e.target.value);
  };

  const handleCross = () => {
    setSearchText("");
    setCrossState(!crossState);
  };

  useEffect(() => {
    getTools()
      .then((response) => {
        if (Array.isArray(response)) {
          setToolsList(response);
          setFilteredToolList(response);
        } else {
          setToolsList([]);
        }
      })
      .catch((error) => {
        console.error("Error fetching tools:", error);
        setToolsList([]);
      });
  }, [crossState]);

  return (
    <div className="mt-4 bg-card p-4 rounded-md">
      <div className="font-bold text-2xl mb-4">Tools/MCP</div>

      <Tabs defaultValue="all" className="w-full">
        <TabsList className="mb-4">
          <TabsTrigger value="all">All Tools</TabsTrigger>
          <TabsTrigger value="custom" className="hidden">Custom Tools</TabsTrigger>
        </TabsList>

        <TabsContent value="all">
          {/* Search Bar */}
          <div className="flex flex-row justify-end items-center border-b pb-4">
            <div className="w-[35%] flex items-center gap-2">
              <div className="w-[80%] border-2 rounded-l flex items-center relative">
                <Input
                  type="text"
                  value={serachText}
                  placeholder="search tool..."
                  onChange={handleSearchText}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      serachRecipe();
                    }
                  }}
                  className="border-0 pr-8 w-full"
                />
                {serachText && (
                  <Cross2Icon
                    width="20"
                    height="20"
                    onClick={handleCross}
                    className="absolute right-2 cursor-pointer"
                  />
                )}
              </div>
              <Button
                size="sm"
                className="rounded-xl bg-primary hover:text-secondarybackground"
                onClick={serachRecipe}
              >
                <MagnifyingGlassIcon width="16" height="16" /> Search
              </Button>
            </div>
          </div>

          {/* Tools Grid */}
          {filteredToolList?.length <= 0 && (
            <p className="text-center mt-2">No Tool Available.</p>
          )}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mt-6">
            {filteredToolList?.map((tool, index) => (
              <Card
                key={index}
                className="p-2 shadow-lg rounded-lg border-2 border-blue-100"
              >
                <CardHeader className="flex p-2">
                  <div className="flex justify-center">
                    <div className="bg-gray-100 h-28 w-28 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
                      {!imageFailures[`tool-${index}`] && tool.image_url ? (
                        <img
                          src={tool.image_url}
                          alt={tool.name}
                          className="h-full w-full rounded-full"
                          onError={() =>
                            setImageFailures((prev) => ({
                              ...prev,
                              [`tool-${index}`]: true
                            }))
                          }
                        />
                      ) : (
                        <span className="text-3xl font-bold ">
                          {tool.name?.substring(0, 2).toUpperCase()}
                        </span>
                      )}
                    </div>
                  </div>
                  <div>
                    <CardTitle className="py-2 text-2lg">
                      <p className="text-lg">{tool.name}</p>
                    </CardTitle>
                    <CardDescription className="h-16 overflow-hidden text-ellipsis line-clamp-3 text-muted-foreground">
                      {tool.description}
                    </CardDescription>
                  </div>
                </CardHeader>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="custom">
          <CreateCustomTool />
        </TabsContent>
      </Tabs>
    </div>
  );
};

export default Page;
