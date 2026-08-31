"use client";
import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Search, ChevronRight, Grid } from "lucide-react";
import { Separator } from "@/components/ui/separator";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { getSolutions } from "@/app/services/solutions";

interface Solution {
  id: string;
  name: string;
  description: string;
  icon: React.ReactNode;
  color: string;
}

const SolutionsPage = () => {
  const [solutions, setSolutions] = useState<Solution[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const router = useRouter();

  useEffect(() => {
    const fetchSolutions = async () => {
      try {
        // Call the API to fetch solutions
        const data = await getSolutions();
        if (!data || data.length === 0) {
          setLoading(false);
          return;
        }
        // Map the API response to the Solution interface
        const fetchedSolutions: Solution[] = data.map((solution: any) => ({
          id: solution.id || "",
          name: solution.name || "",
          description: solution.description || "", // Default icon and color since they're not coming from the API
          icon: <Grid size={24} />,
          color: "bg-orange-500"
        }));

        setSolutions(fetchedSolutions);
        setLoading(false);
      } catch (error) {
        console.error("Error fetching solutions:", error);
        setLoading(false);
      }
    };

    fetchSolutions();
  }, []);

  const handleViewSolution = (id: string) => {
    router.push(`/solutions/${id}`);
  };

  const filteredSolutions = solutions.filter(
    (solution) =>
      solution.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      solution.description.toLowerCase().includes(searchTerm.toLowerCase())
  );

  if (loading) {
    return (
      <div className="flex justify-center items-center h-screen">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-blue-500"></div>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-4 ">
      <div className="">
        <div className="text-secondarybackground font-bold text-2xl mb-4">Solutions</div>
      </div>

      {/* Search Bar */}
      <div className="flex  mb-2">
        <div className="relative w-1/3 min-w-[200px]">
          <div className="flex items-center bg-white rounded-lg shadow-md overflow-hidden px-4 py-2">
            <Search className="text-gray-400 mr-3" size={20} />
            <input
              type="text"
              placeholder="Search solutions..."
              className="w-full py-2 focus:outline-none"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
        </div>
      </div>
      <Separator className="mb-2" />

      {/* Solutions Grid */}
      {filteredSolutions.length === 0 ? (
        <div className="text-center py-8">
          <p className="text-xl text-gray-500">No solutions found matching your search.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredSolutions.map((solution) => (
            <div
              key={solution.id}
              className="bg-white rounded-xl shadow-md overflow-hidden transition-all hover:shadow-xl transform hover:-translate-y-1 duration-300 flex flex-col h-full"
              onClick={() => handleViewSolution(solution.id)}
            >
              <div className={`${solution.color} p-4 flex justify-center`}>
                <div className="w-16 h-16 rounded-full bg-white/20 flex items-center justify-center text-white">
                  {solution.icon}
                </div>
              </div>
              <div className="p-4 flex-grow">
                <h2 className="text-xl font-semibold mb-3">{solution.name}</h2>
                <div className="h-28 relative">
                  <ScrollArea className="h-[150px] w-full pr-4">
                    <p className="text-gray-600">{solution.description}</p>
                  </ScrollArea>
                </div>
              </div>
              <div className="pb-2 flex items-center justify-end">
                <Button variant="link">
                  View Details
                  <ChevronRight className="ml-1" />
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default SolutionsPage;
