import React, { useEffect, useState } from 'react';
import { Settings, HelpCircle, MapPin, Wrench } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { 
  DropdownMenu, 
  DropdownMenuContent, 
  DropdownMenuItem, 
  DropdownMenuSeparator, 
  DropdownMenuTrigger, 
  DropdownMenuCheckboxItem,
  DropdownMenuLabel
} from '@/components/ui/dropdown-menu';
import MiniMapSettingsDialog from './MiniMapSettingsDialog';

interface SettingsMenuProps {
  showMinimap: boolean;
  setShowMinimap: React.Dispatch<React.SetStateAction<boolean>>;
  showToolbar: boolean;
  setShowToolbar: React.Dispatch<React.SetStateAction<boolean>>;
  onHelp: () => void;
  onMiniMapColorsChange?: () => void; // Optional callback for when minimap colors change
}

// Local storage keys
const STORAGE_KEY_MINIMAP = 'flow-editor-show-minimap';
const STORAGE_KEY_TOOLBAR = 'flow-editor-show-toolbar';

const SettingsMenu: React.FC<SettingsMenuProps> = ({
  showMinimap,
  setShowMinimap,
  showToolbar,
  setShowToolbar,
  onHelp,
  onMiniMapColorsChange = () => {} // Default no-op function
}) => {
  const [miniMapDialogOpen, setMiniMapDialogOpen] = useState(false);
  // Load saved preferences on component mount
  useEffect(() => {
    try {
      // Load minimap preference
      const savedMinimapPref = localStorage.getItem(STORAGE_KEY_MINIMAP);
      if (savedMinimapPref !== null) {
        setShowMinimap(savedMinimapPref === 'true');
      }
      
      // Load toolbar preference
      const savedToolbarPref = localStorage.getItem(STORAGE_KEY_TOOLBAR);
      if (savedToolbarPref !== null) {
        setShowToolbar(savedToolbarPref === 'true');
      }
    } catch (error) {
      console.error("Error loading preferences from localStorage:", error);
    }
  }, [setShowMinimap, setShowToolbar]);
  
  // // Handle preference changes with localStorage persistence
  // const handleMinimapChange = (value: boolean) => {
  //   setShowMinimap(value);
  //   try {
  //     localStorage.setItem(STORAGE_KEY_MINIMAP, String(value));
  //   } catch (error) {
  //     console.error("Error saving minimap preference to localStorage:", error);
  //   }
  // };
  
  const handleToolbarChange = (value: boolean) => {
    setShowToolbar(value);
    try {
      localStorage.setItem(STORAGE_KEY_TOOLBAR, String(value));
    } catch (error) {
      console.error("Error saving toolbar preference to localStorage:", error);
    }
  };

  return (
    <>
      <MiniMapSettingsDialog 
        showMinimap={showMinimap}
        setShowMinimap={setShowMinimap}
        onColorsChange={onMiniMapColorsChange}
        open={miniMapDialogOpen}
        onOpenChange={setMiniMapDialogOpen}
      />

      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            size="sm"
            variant="outline"
            className="flex items-center gap-1 rounded"
            title="Settings"
          >
            <Settings className="h-4 w-4" />
            <span className="hidden sm:inline">Settings</span>
          </Button>
        </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-48">
        <DropdownMenuLabel>Editor Settings</DropdownMenuLabel>
        <DropdownMenuSeparator />
        
        <DropdownMenuCheckboxItem
          checked={showToolbar}
          onCheckedChange={handleToolbarChange}
        >
          <Wrench className="mr-2 h-4 w-4" /> 
          Show Toolbar
        </DropdownMenuCheckboxItem>
        
        <DropdownMenuItem
          onClick={() => {
            // Close the dropdown menu first
            document.body.click(); // Force dropdown to close
            // Small timeout to ensure dropdown is closed before dialog opens
            setTimeout(() => {
              setMiniMapDialogOpen(true);
            }, 100);
          }}
        >
          <MapPin className="mr-2 h-4 w-4" />
          MiniMap Settings
        </DropdownMenuItem>
        
        <DropdownMenuSeparator />
        
        <DropdownMenuItem 
          onClick={() => {
            // Close the dropdown menu first
            document.body.click(); // Force dropdown to close
            // Small timeout to ensure dropdown is closed before dialog opens
            setTimeout(() => {
              onHelp();
            }, 100);
          }}
        >
          <HelpCircle className="mr-2 h-4 w-4" /> 
          Help
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
    </>
  );
};

export default SettingsMenu;