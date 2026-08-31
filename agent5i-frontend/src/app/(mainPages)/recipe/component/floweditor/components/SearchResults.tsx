import React from 'react';
import { Button } from '@/components/ui/button';
import { Node } from '@xyflow/react';

interface SearchResultsProps {
  filteredNodes: Node[];
  selectedIndex: number;
  setSelectedIndex: (index: number) => void;
  onNodeClick: (nodeId: string) => void;
  searchQuery: string;
}

// Helper function to highlight matching text
const HighlightText = ({ text, highlight }: { text: string, highlight: string }) => {
  if (!highlight.trim()) {
    return <>{text}</>;
  }
  
  const regex = new RegExp(`(${highlight.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
  const parts = text.split(regex);
  
  return (
    <>
      {parts.map((part, i) => (
        regex.test(part) ? 
          <mark 
            key={i} 
            className="bg-yellow-200 dark:bg-yellow-800 rounded-sm px-0.5 font-medium"
          >
            {part}
          </mark> : 
          <span key={i}>{part}</span>
      ))}
    </>
  );
};

// Function to extract relevant context around match
const extractRelevantContext = (text: string, query: string, contextSize = 30): string => {
  if (!text || !query.trim()) return text;

  const lowercaseText = text.toLowerCase();
  const lowercaseQuery = query.toLowerCase();
  const matchIndex = lowercaseText.indexOf(lowercaseQuery);
  
  if (matchIndex === -1) return text;
  
  // Calculate start and end positions to show context around the match
  let start = Math.max(0, matchIndex - contextSize);
  let end = Math.min(text.length, matchIndex + query.length + contextSize);
  
  // Adjust to not break words
  if (start > 0) {
    // Find the closest space before start
    const prevSpaceIndex = text.lastIndexOf(' ', start);
    if (prevSpaceIndex !== -1 && start - prevSpaceIndex < 10) {
      start = prevSpaceIndex + 1;
    }
  }
  
  if (end < text.length) {
    // Find the closest space after end
    const nextSpaceIndex = text.indexOf(' ', end);
    if (nextSpaceIndex !== -1 && nextSpaceIndex - end < 10) {
      end = nextSpaceIndex;
    }
  }
  
  // Add ellipsis if we're not showing the full text
  let result = text.substring(start, end);
  if (start > 0) result = '...' + result;
  if (end < text.length) result = result + '...';
  
  return result;
};

const SearchResults: React.FC<SearchResultsProps> = ({
  filteredNodes,
  selectedIndex,
  setSelectedIndex,
  onNodeClick,
  searchQuery
}) => {
  const query = searchQuery.toLowerCase();

  if (filteredNodes.length === 0) {
    return (
      <div className="absolute w-full mt-1 max-h-60 overflow-y-auto z-50 bg-background rounded-md shadow-md border border-border">
        <div className="text-xs text-muted-foreground p-3">No match found</div>
      </div>
    );
  }

  return (
    <div className="absolute w-full mt-1 max-h-60 overflow-y-auto z-50 bg-background rounded-md shadow-md border border-border flex flex-col">
      {filteredNodes.map((node, index) => {
        // Determine which field matched and should be highlighted
        const matchInfo = (node as any)._matchInfo || {};
        const label = typeof node.data?.label === 'string' ? node.data.label : '';
        const name = typeof node.data?.name === 'string' ? node.data.name : '';
        const title = typeof node.data?.title === 'string' ? node.data.title : '';
        const description = typeof node.data?.description === 'string' ? node.data.description : '';
        const id = node.id;

        // Determine display text for main line (use the first available field)
        const displayText = label || name || title || id;
        
        // Extract relevant context for description if it contains the match
        const contextDescription = matchInfo.descriptionMatch ? 
          extractRelevantContext(description, searchQuery) : 
          description;

        return (
          <Button
            key={node.id}
            variant="ghost"
            className={`text-left justify-start text-xs h-auto py-2 px-3 rounded-none ${
              selectedIndex === index 
              ? 'bg-accent text-accent-foreground' 
              : 'hover:bg-accent/50'
            }`}
            onMouseEnter={() => setSelectedIndex(index)}
            onMouseDown={(e) => {
              // Use mousedown instead of click to handle before the blur event
              e.preventDefault();
              // console.log(`Node mousedown: ${node.id}`);
              onNodeClick(node.id);
            }}
          >
            <div className="flex flex-col w-full">
              <div className="flex items-center gap-1 justify-between">
                <span className="font-medium truncate">
                  {/* Show highlighted text if this is the matching field */}
                  {matchInfo.labelMatch || matchInfo.nameMatch || matchInfo.titleMatch || matchInfo.idMatch ? (
                    <HighlightText text={displayText} highlight={query} />
                  ) : (
                    displayText
                  )}
                </span>
                {/* Show match indicator */}
                {matchInfo && (
                  <span className="text-[9px] px-1 py-0.5 rounded bg-primary/20 text-primary-foreground whitespace-nowrap">
                    {matchInfo.labelMatch ? 'label' : 
                     matchInfo.nameMatch ? 'name' : 
                     matchInfo.titleMatch ? 'title' : 
                     matchInfo.idMatch ? 'id' : 'desc'}
                  </span>
                )}
              </div>
              
              {/* Show relevant part of description with highlighting */}
              {contextDescription && (
                <span className="text-muted-foreground text-[10px] max-w-full line-clamp-2">
                  {matchInfo.descriptionMatch ? (
                    <HighlightText text={contextDescription} highlight={query} />
                  ) : (
                    contextDescription
                  )}
                </span>
              )}
            </div>
          </Button>
        );
      })}
    </div>
  );
};

export default SearchResults;