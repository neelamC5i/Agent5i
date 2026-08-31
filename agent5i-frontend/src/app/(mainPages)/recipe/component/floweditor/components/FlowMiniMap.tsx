import React, { useEffect, useState } from "react";
import { MiniMap } from "@xyflow/react";
import { getMiniMapColors } from "../utils/MiniMapSettings";

interface FlowMiniMapProps {
  theme?: string;
}

/**
 * Enhanced MiniMap component with realistic node coloring based on node types
 * Designed to better match the actual appearance of nodes in the flow
 * Supports user-customizable colors via the settings menu
 */
const FlowMiniMap: React.FC<FlowMiniMapProps> = ({ theme = "light" }) => {
  const isDarkTheme = theme === "dark";
  
  // Load user's color preferences
  const [colors, setColors] = useState(() => getMiniMapColors(isDarkTheme));
  
  // Update colors when theme changes or when colors are updated in settings
  useEffect(() => {
    const updateColors = () => {
      setColors(getMiniMapColors(isDarkTheme));
    };
    
    // Update colors initially and when theme changes
    updateColors();
    
    // Listen for storage changes in case colors are updated in another component
    const handleStorageChange = (event: StorageEvent) => {
      if (event.key === 'flow-editor-minimap-colors') {
        updateColors();
      }
    };
    
    window.addEventListener('storage', handleStorageChange);
    return () => {
      window.removeEventListener('storage', handleStorageChange);
    };
  }, [isDarkTheme]);
  
  // Helper function to add opacity to a hex color
  const addOpacity = (hexColor: string, opacity: number): string => {
    try {
      if (!hexColor || !hexColor.startsWith('#') || hexColor.length < 7) {
        return `rgba(0, 0, 0, ${opacity})`;
      }
      // Convert hex to RGB
      const r = parseInt(hexColor.slice(1, 3), 16);
      const g = parseInt(hexColor.slice(3, 5), 16);
      const b = parseInt(hexColor.slice(5, 7), 16);
      
      // Return rgba color with the specified opacity
      return `rgba(${r}, ${g}, ${b}, ${opacity})`;
    } catch (e) {
      console.error('Error parsing color:', e);
      return `rgba(0, 0, 0, ${opacity})`;
    }
  };

  return (
    <MiniMap 
      aria-label="Flow MiniMap"
      pannable 
      zoomable 
      style={{ width: 200, height: 100 }}
      nodeStrokeWidth={5}
      nodeStrokeColor={(node) => {
        // Use selected color from user preferences for selected nodes
        if (node.selected) return colors.selected || 'red';
        
        // For non-sticky notes, add a visible border to help differentiate when overlapping
        if (node.type !== 'sticky-note') {
          return colors.stroke || (isDarkTheme ? '#555' : '#ddd');
        }
        
        // No stroke for sticky notes
        return 'transparent';
      }}
      nodeColor={(node) => {
        // Handle sticky notes with custom colors but make them semi-transparent
        if (node.type === 'sticky-note' && node.data && typeof node.data.bgColor === 'string') {
          // Make sticky notes semi-transparent to prevent them from overwhelming the map
          return addOpacity(node.data.bgColor, 0.5);
        } 
        
        // Handle workflow nodes with vibrant colors to stand out when overlapping with sticky notes
        switch (node.type) {
          case 'for-loop-start':
            return colors['for-loop-start']
          case 'for-loop-end':
            return colors['for-loop-end'] 
          case 'sticky-note':
            // For sticky notes without custom color, use the default sticky color
            return colors['sticky-note'] 
          case 'custom':
            return colors.custom 
          default:
            // Default color for any other node types - brighter to ensure visibility
            return isDarkTheme ? '#999' : '#666';
        }
      }}
      nodeBorderRadius={2}
      maskColor={theme === "dark" ? 'rgba(0, 0, 0, 0.5)' : 'rgba(240, 240, 240, 0.7)'}
      bgColor={colors.background || (isDarkTheme ? '#444' : '#fff')}
    />
  );
};

export default FlowMiniMap;


