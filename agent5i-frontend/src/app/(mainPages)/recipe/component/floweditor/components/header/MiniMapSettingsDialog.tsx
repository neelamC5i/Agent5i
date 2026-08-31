import React, { useState, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog';
import { MapPin, RefreshCw } from 'lucide-react';
import { useTheme } from 'next-themes';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Switch } from '@/components/ui/switch';
import { Label } from '@/components/ui/label';
import {
  DEFAULT_COLORS,
  DARK_COLORS,
  getMiniMapColors,
  saveMiniMapColors,
  resetMiniMapColors
} from '../../utils/MiniMapSettings';

// Custom ColorPickerItem component specifically for the dialog
const ColorPickerItem = ({
  label,
  color,
  onChange,
  onReset
}: {
  label: string;
  color: string;
  onChange: (value: string) => void;
  onReset?: () => void;
}) => {
  return (
    <div className="flex flex-col space-y-2 mb-4">
      <div className="flex justify-between items-center">
        <label htmlFor={`color-${label}`} className="text-sm font-medium">
          {label}
        </label>
        {onReset && (
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6"
            onClick={onReset}
            title="Reset to default"
          >
            <RefreshCw className="h-3 w-3" />
          </Button>
        )}
      </div>

      <div className="flex space-x-2">
        <input
          id={`color-${label}`}
          type="color"
          value={color}
          onChange={(e) => onChange(e.target.value)}
          className="w-10 h-8 p-0 border-none cursor-pointer"
        />
        <input
          type="text"
          value={color}
          onChange={(e) => onChange(e.target.value)}
          className="flex h-8 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-sm transition-colors file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
        />
      </div>
    </div>
  );
};

interface MiniMapSettingsDialogProps {
  onColorsChange: () => void;
  showMinimap: boolean;
  setShowMinimap: React.Dispatch<React.SetStateAction<boolean>>;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}

const MiniMapSettingsDialog: React.FC<MiniMapSettingsDialogProps> = ({
  onColorsChange,
  showMinimap,
  setShowMinimap,
  open = false,
  onOpenChange
}) => {
  const { theme } = useTheme();
  const isDarkTheme = theme === 'dark';
  const [colors, setColors] = useState<Record<string, string>>(getMiniMapColors(isDarkTheme));
  const [dialogOpen, setDialogOpen] = useState(open);

  // Sync internal state with props
  useEffect(() => {
    setDialogOpen(open);
  }, [open]);

  // Notify parent component of open state changes
  const handleOpenChange = (newOpen: boolean) => {
    setDialogOpen(newOpen);
    if (onOpenChange) {
      onOpenChange(newOpen);
    }
  };

  // Update colors when theme changes
  useEffect(() => {
    setColors(getMiniMapColors(isDarkTheme));
  }, [isDarkTheme]);

  // Update localStorage when showMinimap changes
  const handleMinimapToggle = (checked: boolean) => {
    setShowMinimap(checked);
    try {
      localStorage.setItem('flow-editor-show-minimap', String(checked));
    } catch (error) {
      console.error("Error saving minimap preference:", error);
    }
  };

  const handleColorChange = (key: string, value: string) => {
    const newColors = { ...colors, [key]: value };
    setColors(newColors);
    // We'll save only when the user clicks "Save" button
  };

  const handleSaveChanges = () => {
    saveMiniMapColors(colors);
    onColorsChange();
    handleOpenChange(false);
  };

  const handleReset = () => {
    const defaultColors = resetMiniMapColors(isDarkTheme);
    setColors(defaultColors);
    onColorsChange();
    handleOpenChange(false);
  };

  const resetSingleColor = (key: string) => {
    const defaultValue = isDarkTheme
      ? DARK_COLORS[key as keyof typeof DARK_COLORS]
      : DEFAULT_COLORS[key as keyof typeof DEFAULT_COLORS];

    if (defaultValue) {
      handleColorChange(key, defaultValue);
    }
  };

  return (
    <Dialog open={dialogOpen} onOpenChange={handleOpenChange}>
      {!onOpenChange && (
        <DialogTrigger asChild>
          <div className="flex items-center">
            <MapPin className="mr-2 h-4 w-4" />
            <span className="">MiniMap Settings</span>
          </div>
        </DialogTrigger>
      )}

      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <DialogTitle>MiniMap Settings</DialogTitle>
          <DialogDescription>
            Configure the MiniMap visibility and appearance
          </DialogDescription>
        </DialogHeader>

        <div className="flex items-center space-x-2 py-4 border-b">
          <Switch
            id="minimap-toggle"
            checked={showMinimap}
            onCheckedChange={handleMinimapToggle}
          />
          <Label htmlFor="minimap-toggle" className="font-medium">Show MiniMap</Label>
        </div>

        <div className="">
          <h4 className="font-semibold">Color Settings</h4>
          {!showMinimap && (
            <p className="text-sm text-muted-foreground">
              Enable MiniMap to apply color settings
            </p>
          )}
        </div>

        <div className={!showMinimap ? "opacity-50 pointer-events-none" : ""}>
          <ScrollArea className="h-[350px] pr-4">
            <div className="space-y-1">
              <ColorPickerItem
                label="Regular Nodes"
                color={colors.custom}
                onChange={(value) => handleColorChange('custom', value)}
                onReset={() => resetSingleColor('custom')}
              />
              <ColorPickerItem
                label="For Loop Start"
                color={colors['for-loop-start']}
                onChange={(value) => handleColorChange('for-loop-start', value)}
                onReset={() => resetSingleColor('for-loop-start')}
              />
              <ColorPickerItem
                label="For Loop End"
                color={colors['for-loop-end']}
                onChange={(value) => handleColorChange('for-loop-end', value)}
                onReset={() => resetSingleColor('for-loop-end')}
              />
              <ColorPickerItem
                label="Sticky Notes (Default)"
                color={colors['sticky-note']}
                onChange={(value) => handleColorChange('sticky-note', value)}
                onReset={() => resetSingleColor('sticky-note')}
              />
            </div>
          </ScrollArea>
        </div>

        <DialogFooter className="flex justify-between">
          <Button
            variant="outline"
            onClick={handleReset}
            className="mr-auto"
            disabled={!showMinimap}
          >
            <RefreshCw className="mr-2 h-4 w-4" />
            Reset All Colors
          </Button>

          <div className="flex gap-2">
            <Button
              variant="outline"
              onClick={() => handleOpenChange(false)}
            >
              Cancel
            </Button>
            <Button
              onClick={handleSaveChanges}
              disabled={!showMinimap}
            >
              Save Changes
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default MiniMapSettingsDialog;
