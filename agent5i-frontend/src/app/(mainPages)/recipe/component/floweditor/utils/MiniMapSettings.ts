// MiniMap color settings

// LocalStorage keys
export const STORAGE_KEY_MINIMAP_COLORS = 'flow-editor-minimap-colors';

// Default colors
export const DEFAULT_COLORS = {
  custom: '#38bdf8',       // Regular nodes (lime)
  'for-loop-start': '#32CD32', // For loop start nodes (blue)
  'for-loop-end': '#32CD32',   // For loop end nodes (lighter blue)
  'sticky-note': '#ff9500',    // Default color for sticky notes (orange)
  selected: '#ff0072',     // Selected node border color (pink)
  // stroke: '#666666',       // Default node stroke (gray)
  // background: '#f8f8f8',   // MiniMap background (light gray)
};

// Dark theme default colors
export const DARK_COLORS = {
  custom: '#38bdf8',       // Regular nodes (green)
  'for-loop-start': '#32CD32', // For loop start nodes (blue)
  'for-loop-end': '#32CD32',   // For loop end nodes (lighter blue)
  'sticky-note': '#ff9500',    // Default color for sticky notes (orange)
  selected: '#ff0072',     // Selected node border color (pink)
  // stroke: '#9ca3af',       // Default node stroke (gray)
  // background: '#1e1e1e',   // MiniMap background (dark gray)
};

// Get saved or default colors
export function getMiniMapColors(isDarkTheme: boolean) {
  try {
    const savedColors = localStorage.getItem(STORAGE_KEY_MINIMAP_COLORS);
    if (savedColors) {
      return JSON.parse(savedColors);
    }
  } catch (error) {
    console.error("Error loading minimap colors from localStorage:", error);
  }
  
  // Return default colors based on theme
  return isDarkTheme ? DARK_COLORS : DEFAULT_COLORS;
}

// Save colors to localStorage
export function saveMiniMapColors(colors: Record<string, string>) {
  try {
    localStorage.setItem(STORAGE_KEY_MINIMAP_COLORS, JSON.stringify(colors));
  } catch (error) {
    console.error("Error saving minimap colors to localStorage:", error);
  }
}

// Reset colors to defaults
export function resetMiniMapColors(isDarkTheme: boolean) {
  try {
    // Delete the localStorage key completely instead of overwriting it
    localStorage.removeItem(STORAGE_KEY_MINIMAP_COLORS);
  } catch (error) {
    console.error("Error removing minimap colors from localStorage:", error);
  }
  
  // Return the default colors based on theme
  return isDarkTheme ? DARK_COLORS : DEFAULT_COLORS;
}
