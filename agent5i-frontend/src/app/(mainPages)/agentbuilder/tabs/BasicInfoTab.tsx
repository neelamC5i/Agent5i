"use client";
import React, { useState, useRef, useEffect } from "react";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { 
  Upload, 
  X,
  Edit3
} from "lucide-react";
import { useToast } from "@/hooks/use-toast";

// Pending image data to be uploaded after agent creation
export interface PendingImageData {
  file: File | null;       // The raw file to upload
  previewUrl: string;      // Local object URL or icon path for instant preview
  type: 'file' | 'icon' | 'none';
  isProcessing?: boolean;  // True while an icon is being fetched/prepared for upload
}

interface BasicInfoTabProps {
  formData: {
    name: string;
    description: string;
    category: string;
    image_url?: string;
  };
  handleChange: (e: any) => void;
  onPendingImageChange: (pendingImage: PendingImageData) => void;
  categories: string[];
  selectedCategory: string;
  customCategory: string;
  setCustomCategory: (value: string) => void;
  handleCategoryChange: (value: string) => void;
  imageProcessing?: boolean;
}

const BasicInfoTab: React.FC<BasicInfoTabProps> = ({
  formData,
  handleChange,
  onPendingImageChange,
  categories,
  selectedCategory,
  customCategory,
  setCustomCategory,
  handleCategoryChange,
  imageProcessing = false,
}) => {
  const [previewUrl, setPreviewUrl] = useState<string | null>(formData.image_url || null);
  const [iconDialogOpen, setIconDialogOpen] = useState(false);
  const { toast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Clean up object URLs on unmount
  const objectUrlRef = useRef<string | null>(null);
  useEffect(() => {
    return () => {
      if (objectUrlRef.current) {
        URL.revokeObjectURL(objectUrlRef.current);
      }
    };
  }, []);

  // Default avatar icons for different agent types using static SVG files
  const defaultIcons = [
    { name: "Bot", svgPath: "/icons/bot.svg", color: "bg-blue-500", category: "General" },
    { name: "Brain", svgPath: "/icons/brain.svg", color: "bg-purple-500", category: "AI/ML" },
    { name: "MessageSquare", svgPath: "/icons/message-square.svg", color: "bg-green-500", category: "Chat" },
    { name: "Zap", svgPath: "/icons/zap.svg", color: "bg-yellow-500", category: "Automation" },
    { name: "Settings", svgPath: "/icons/settings.svg", color: "bg-gray-500", category: "System" },
    { name: "Search", svgPath: "/icons/search.svg", color: "bg-orange-500", category: "Search" },
    { name: "FileText", svgPath: "/icons/file-text.svg", color: "bg-blue-600", category: "Document" },
    { name: "Database", svgPath: "/icons/database.svg", color: "bg-indigo-500", category: "Data" },
    { name: "TrendingUp", svgPath: "/icons/trending-up.svg", color: "bg-emerald-500", category: "Analytics" },
    { name: "Shield", svgPath: "/icons/shield.svg", color: "bg-red-500", category: "Security" },
    { name: "Code", svgPath: "/icons/code.svg", color: "bg-slate-600", category: "Development" },
    { name: "Palette", svgPath: "/icons/palette.svg", color: "bg-pink-500", category: "Creative" },
    { name: "Briefcase", svgPath: "/icons/briefcase.svg", color: "bg-amber-600", category: "Business" },
    { name: "GraduationCap", svgPath: "/icons/graduation-cap.svg", color: "bg-cyan-500", category: "Education" },
  ];

  const handleFileUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    // Validate file type and size locally
    const validTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp'];
    if (!validTypes.includes(file.type)) {
      toast({
        title: "Invalid File",
        description: "Please select a valid image file (JPEG, PNG, GIF, or WebP)",
        variant: "destructive"
      });
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      toast({
        title: "File Too Large",
        description: "File size must be less than 5MB",
        variant: "destructive"
      });
      return;
    }

    // Clean up previous object URL
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current);
    }

    // Create instant preview
    const localUrl = URL.createObjectURL(file);
    objectUrlRef.current = localUrl;
    setPreviewUrl(localUrl);

    // Pass pending image data to parent — no API call yet
    onPendingImageChange({ file, previewUrl: localUrl, type: 'file' });
  };

  const handleIconSelect = async (iconName: string, svgPath: string) => {
    setIconDialogOpen(false);
    setPreviewUrl(svgPath);
    onPendingImageChange({ file: null, previewUrl: svgPath, type: 'icon', isProcessing: true });

    try {
      const response = await fetch(svgPath);
      if (!response.ok) {
        throw new Error(`Failed to load icon (${response.status})`);
      }
      const svgBlob = await response.blob();
      const svgFile = new File([svgBlob], `${iconName}.svg`, { type: 'image/svg+xml' });
      onPendingImageChange({ file: svgFile, previewUrl: svgPath, type: 'icon', isProcessing: false });
    } catch {
      setPreviewUrl(null);
      onPendingImageChange({ file: null, previewUrl: '', type: 'none', isProcessing: false });
      toast({
        title: "Icon selection failed",
        description: "Could not prepare the selected icon. Please try again or upload an image.",
        variant: "destructive",
      });
    }
  };

  const removeAvatar = () => {
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current);
      objectUrlRef.current = null;
    }
    setPreviewUrl(null);
    onPendingImageChange({ file: null, previewUrl: '', type: 'none' });
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const renderAvatarPreview = () => {
    if (previewUrl) {
      return (
        <div className="relative">
          <img 
            src={previewUrl} 
            alt="Agent Avatar" 
            className="w-20 h-20 rounded-full object-cover border-4 border-white shadow-lg"
          />
          <Button
            type="button"
            variant="destructive"
            size="sm"
            className="absolute -top-2 -right-2 h-6 w-6 rounded-full p-0"
            onClick={removeAvatar}
          >
            <X className="h-3 w-3" />
          </Button>
        </div>
      );
    } else {
      return (
        <div className="w-20 h-20 rounded-full overflow-hidden shadow-lg border-4 border-white">
          <img 
            src="/icons/bot.svg" 
            alt="Default Agent" 
            className="w-full h-full object-cover"
          />
        </div>
      );
    }
  };

  return (
    <div className="space-y-6">
      {/* Avatar Section */}
      <div className="space-y-3">
        <Label>Agent Avatar</Label>
        <div className="flex items-center gap-4 p-4 border rounded-lg bg-muted/20">
          {renderAvatarPreview()}
          
          <div className="flex-1 space-y-2">
            <div className="flex gap-2">
              <input
                ref={fileInputRef}
                type="file"
                accept="image/*"
                onChange={handleFileUpload}
                className="hidden"
              />
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => fileInputRef.current?.click()}
                className="flex items-center gap-2"
              >
                <Upload className="h-4 w-4" />
                Upload Image
              </Button>
              
              <Dialog open={iconDialogOpen} onOpenChange={setIconDialogOpen}>
                <DialogTrigger asChild>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="flex items-center gap-2"
                  >
                    <Edit3 className="h-4 w-4" />
                    Choose Icon
                  </Button>
                </DialogTrigger>
                <DialogContent className="max-w-2xl">
                  <DialogHeader>
                    <DialogTitle>Choose Agent Icon</DialogTitle>
                  </DialogHeader>
                  <div className="space-y-4">
                    <div className="grid grid-cols-3 sm:grid-cols-4 gap-3 max-h-80 overflow-y-auto px-1">
                      {defaultIcons.map((iconData) => (
                        <div 
                          key={iconData.name}
                          className="flex flex-col items-center space-y-2 min-w-0"
                        >
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            className="h-14 w-14 p-1 rounded-xl transition-all hover:bg-muted border-2 border-transparent hover:border-primary/20"
                            onClick={() => handleIconSelect(iconData.name, iconData.svgPath)}
                            title={`${iconData.name} (${iconData.category})`}
                          >
                            <img 
                              src={iconData.svgPath}
                              alt={iconData.name}
                              className="w-full h-full rounded-lg object-cover"
                            />
                          </Button>
                          <div className="text-center min-w-0 w-full">
                            <Badge variant="secondary" className="text-xs mt-1 max-w-full truncate">
                              {iconData.category}
                            </Badge>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </DialogContent>
              </Dialog>
            </div>
            
            {previewUrl && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={removeAvatar}
                className="text-muted-foreground hover:text-destructive"
              >
                Remove image
              </Button>
            )}
            
            <p className="text-xs text-muted-foreground">
              {imageProcessing
                ? "Preparing icon…"
                : previewUrl
                  ? "Image selected — will be uploaded when you save"
                  : "No image selected"}
            </p>
          </div>
        </div>
      </div>

      {/* Existing form fields */}
      <div>
        <Label htmlFor="name">Agent Name</Label>
        <Input
          id="name"
          name="name"
          value={formData.name}
          onChange={handleChange}
          placeholder="Enter agent name..."
          required
        />
      </div>

      <div>
        <Label htmlFor="description">Description</Label>
        <Textarea
          id="description"
          name="description"
          value={formData.description}
          onChange={handleChange}
          placeholder="Describe what this agent does..."
          className="min-h-[100px]"
        />
      </div>

      <div>
        <Label htmlFor="category">Category</Label>
        <Select value={selectedCategory} onValueChange={handleCategoryChange}>
          <SelectTrigger>
            <SelectValue placeholder="Select a category" />
          </SelectTrigger>
          <SelectContent>
            {categories.map((category) => (
              <SelectItem key={category} value={category}>
                {category}
              </SelectItem>
            ))}
            <SelectItem value="custom">+ Add Custom Category</SelectItem>
          </SelectContent>
        </Select>
        
        {selectedCategory === "custom" && (
          <Input
            value={customCategory}
            onChange={(e) => setCustomCategory(e.target.value)}
            placeholder="Enter custom category..."
            className="mt-2"
          />
        )}
      </div>
    </div>
  );
};

export default BasicInfoTab;