import React, { useState, useEffect } from 'react';
import { Search, X } from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Node } from '@xyflow/react';
import SearchResults from '../SearchResults';

interface SearchBarProps {
  searchQuery: string;
  onSearchChange: (query: string) => void;
  nodes: Node[];
  stickynotes: Node[];
  onNodeSelect: (nodeId: string) => void;
}

const SearchBar: React.FC<SearchBarProps> = ({
  searchQuery,
  onSearchChange,
  nodes,
  stickynotes,
  onNodeSelect
}) => {
  const [selectedIndex, setSelectedIndex] = useState(-1);
  const [showSearchResults, setShowSearchResults] = useState(false);

  // Filter nodes based on search query
  const filteredNodes = searchQuery.trim()
    ? [...nodes, ...stickynotes].filter(node => {
      const query = searchQuery.toLowerCase();

      // Search in label, ID, name, title, description
      const labelMatch = typeof node.data?.label === 'string' &&
        node.data.label.toLowerCase().includes(query);
      const idMatch = node.id.toLowerCase().includes(query);
      const nameMatch = typeof node.data?.name === 'string' &&
        node.data.name.toLowerCase().includes(query);
      const titleMatch = typeof node.data?.title === 'string' &&
        node.data.title.toLowerCase().includes(query);
      const descriptionMatch = typeof node.data?.description === 'string' &&
        node.data.description.toLowerCase().includes(query);

      // Add match info to node data for display  
      if (labelMatch || idMatch || nameMatch || titleMatch || descriptionMatch) {
        // Create a non-mutating extension of the node
        (node as any)._matchInfo = {
          labelMatch,
          idMatch,
          nameMatch,
          titleMatch,
          descriptionMatch,
          query // Store the query that matched
        };
        return true;
      }
      return false;
    })
    : [];

  // Handle node selection
  const handleNodeClick = (nodeId: string) => {
    // console.log(`Node clicked: ${nodeId}`);
    
    onNodeSelect(nodeId);
    onSearchChange(''); // Clear search query
    setShowSearchResults(false);
  };

  // Reset selected index when search query changes
  useEffect(() => {
    setSelectedIndex(-1);
    setShowSearchResults(!!searchQuery.trim());
  }, [searchQuery]);

  // Handle keyboard navigation
  const handleKeyDown = (e: React.KeyboardEvent) => {
    // Only handle keyboard if we have search results and they're visible
    if (filteredNodes.length === 0 || !showSearchResults) return;

    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        setSelectedIndex(prev =>
          prev < filteredNodes.length - 1 ? prev + 1 : 0
        );
        break;
      case 'ArrowUp':
        e.preventDefault();
        setSelectedIndex(prev =>
          prev > 0 ? prev - 1 : filteredNodes.length - 1
        );
        break;
      case 'Enter':
        if (selectedIndex >= 0 && selectedIndex < filteredNodes.length) {
          e.preventDefault();
          handleNodeClick(filteredNodes[selectedIndex].id);
        }
        break;
      case 'Escape':
        e.preventDefault();
        setShowSearchResults(false);
        break;
    }
  };
  
  return (
    <div className="flex-grow max-w-md mx-4 relative">
      <div className="relative">
        <Search className="absolute left-2 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <Input
          type="text"
          autoComplete="off"
          placeholder="Search..."
          value={searchQuery}
          onChange={(e) => {
            if (e.target.value !== searchQuery) {
              onSearchChange(e.target.value);
            }
          }}
          onKeyDown={handleKeyDown}
          onFocus={() => {
            if (searchQuery.trim()) {
              setShowSearchResults(true);
            }
          }}
          onBlur={() => {
            // Use a longer delay to ensure click events have time to process completely
            setTimeout(() => setShowSearchResults(false), 300);
            onSearchChange(''); // Clear search on blur
            
          }}
          className="pl-8 h-8"
        />

        {/* Clear search button */}
        {searchQuery && (
          <button
            className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            onClick={() => onSearchChange('')}
          >
            <X size={14} />
          </button>
        )}
      </div>

      {/* Search results dropdown */}
      {showSearchResults && searchQuery.trim() && (
        <SearchResults
          filteredNodes={filteredNodes}
          selectedIndex={selectedIndex}
          setSelectedIndex={setSelectedIndex}
          onNodeClick={handleNodeClick}
          searchQuery={searchQuery} // Add this prop
        />
      )}
    </div>
  );
};

export default SearchBar;