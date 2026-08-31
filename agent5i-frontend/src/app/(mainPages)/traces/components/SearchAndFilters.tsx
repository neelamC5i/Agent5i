import React from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent } from "@/components/ui/card";
import { Search } from "lucide-react";

interface SearchAndFiltersProps {
  searchName: string;
  onSearchNameChange: (value: string) => void;
  onSearch: () => void;
  onClear: () => void;
  loading: boolean;
}

export const SearchAndFilters: React.FC<SearchAndFiltersProps> = ({
  searchName,
  onSearchNameChange,
  onSearch,
  onClear,
  loading
}) => {
  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter") {
      onSearch();
    }
  };

  return (
    <Card>
      <CardContent className="pt-6">
        <div className="flex items-end gap-4">
          <div className="flex-1">
            <Label htmlFor="search-name">Agent Name</Label>
            <Input
              id="search-name"
              placeholder="Search by agent name..."
              value={searchName}
              onChange={(e) => onSearchNameChange(e.target.value)}
              onKeyPress={handleKeyPress}
            />
          </div>
          <Button onClick={onSearch} disabled={loading}>
            <Search className="h-4 w-4 mr-2" />
            Search
          </Button>
          {searchName && (
            <Button variant="outline" onClick={onClear}>
              Clear
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
};