import { useState, useEffect } from "react";
import { ChevronDown, ChevronUp, PlusCircle, MinusCircle, InfoIcon } from "lucide-react";
import { TooltipProvider, Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";


interface SuggestedLayer {
  name: string;
  reason: string;
  layer_to_remove: boolean;
}

interface LayerSelectionProps {
  layersData: Record<string, string[]>;
  suggestedLayers: SuggestedLayer[];
  setSelectedLayersToExport: (layers: string[]) => void;
}

const LayerSelection: React.FC<LayerSelectionProps> = ({ layersData, suggestedLayers, setSelectedLayersToExport }) => {
  const [expandedCategories, setExpandedCategories] = useState<Record<string, boolean>>({});
  const [layers, setLayers] = useState<Record<string, string[]>>(layersData);
  const [selectedLayers, setSelectedLayers] = useState<Record<string, string[]>>({});

  useEffect(() => {
    if (suggestedLayers.length > 0) {
      const preselectedLayers: Record<string, string[]> = {};
      const updatedLayers = { ...layersData };

      suggestedLayers.forEach(({ name, layer_to_remove }) => {
        if (layer_to_remove) {
          for (const category in updatedLayers) {
            if (updatedLayers[category].includes(name)) {
              preselectedLayers[category] = [...(preselectedLayers[category] || []), name];
              updatedLayers[category] = updatedLayers[category].filter((layer) => layer !== name);
              if (updatedLayers[category].length === 0) {
                delete updatedLayers[category];
              }
              break;
            }
          }
        }
      });

      setSelectedLayers(preselectedLayers);
      setLayers(updatedLayers);
      setSelectedLayersToExport(Object.values(preselectedLayers).flat());
    }
  }, []);

  const toggleCategory = (category: string) => {
    setExpandedCategories((prev) => ({
      ...prev,
      [category]: !prev[category],
    }));
  };

  const handleLayerChange = (category: string, layer: string, isAdding: boolean) => {
    setLayers((prev) => {
      const newLayers = { ...prev };
      if (isAdding) {
        newLayers[category] = newLayers[category].filter((l) => l !== layer);
        if (newLayers[category].length === 0) {
          delete newLayers[category];
        }
      } else {
        newLayers[category] = [...(newLayers[category] || []), layer];
      }
      return newLayers;
    });

    setSelectedLayers((prev) => {
      const updated = { ...prev };
      if (isAdding) {
        updated[category] = [...(updated[category] || []), layer];
      } else {
        updated[category] = updated[category].filter((l) => l !== layer);
        if (updated[category].length === 0) {
          delete updated[category];
        }
      }
      setSelectedLayersToExport(Object.values(updated).flat());
      return updated;
    });
  };

  const handleCategoryChange = (category: string, isAdding: boolean) => {
    setSelectedLayers((prevSelected) => {
      const updatedSelected = { ...prevSelected };
      if (isAdding) {
        if (layers[category]) {
          updatedSelected[category] = [...(updatedSelected[category] || []), ...layers[category]];
        }
      } else {
        delete updatedSelected[category];
      }
      setSelectedLayersToExport(Object.values(updatedSelected).flat());
      return updatedSelected;
    });

    setLayers((prev) => {
      const newLayers = { ...prev };
      if (isAdding) {
        delete newLayers[category];
      } else {
        newLayers[category] = [...(layersData[category] || [])];
      }
      return newLayers;
    });
    setExpandedCategories((prev) => ({ ...prev, [category]: isAdding }));
  };

  return (
    <TooltipProvider>
      <div className="p-4 overflow-auto">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <h4 className="font-semibold text-xl text-center mb-2">All AutoCAD Layers</h4>
            <div className="max-h-80 overflow-auto border p-2 rounded-md">
              {Object.keys(layers).map((category) => (
                <div key={category} className="mb-2">
                  <div className="flex items-center justify-between bg-primary-foreground p-2 rounded-md cursor-pointer" onClick={() => toggleCategory(category)}>
                    <span className="font-semibold">{category}</span>
                    <div className="flex gap-2">
                      <button onClick={() => handleCategoryChange(category, true)} className="text-green-500">
                        <PlusCircle size={16} />
                      </button>
                      {expandedCategories[category] ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                    </div>
                  </div>
                  {expandedCategories[category] && layers[category].map((layer) => (
                    <div key={layer} className="flex items-center justify-between p-2 border-b">
                      <div className="flex gap-2">
                        <span className="text-sm">{layer}</span>
                        <Tooltip>
                          <TooltipTrigger>
                            <InfoIcon height={16} width={16} className="cursor-pointer" />
                          </TooltipTrigger>
                          <TooltipContent className="p-2 bg-gray-400 rounded-xl">
                            <p>{suggestedLayers.find((s) => s.name === layer)?.reason || "No reason provided"}</p>
                          </TooltipContent>
                        </Tooltip>
                      </div>

                      <button onClick={() => handleLayerChange(category, layer, true)} className="p-1 rounded-md text-green-500">
                        <PlusCircle size={16} />
                      </button>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>

          <div>
            <h4 className="font-semibold text-xl text-center mb-2">Layers to be frozen</h4>
            <div className="max-h-80 overflow-auto border p-2 rounded-md">
              {Object.keys(selectedLayers).map((category) => (
                <div key={category} className="mb-2">
                  <div className="flex items-center justify-between bg-primary-foreground p-2 rounded-md cursor-pointer" onClick={() => toggleCategory(category)}>
                    <span className="font-semibold">{category}</span>
                    <div className="flex gap-2">
                      <button onClick={(e) => { e.stopPropagation(); handleCategoryChange(category, false); }} className="text-red-500">
                        <MinusCircle size={16} />
                      </button>
                      {expandedCategories[category] ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                    </div>
                  </div>
                  {expandedCategories[category] && selectedLayers[category].map((layer) => (
                    <div key={layer} className="flex items-center justify-between p-2 border-b">
                      <div className="flex gap-2">
                        <span className="text-sm">{layer}</span>
                        <Tooltip>
                          <TooltipTrigger>
                            <InfoIcon height={16} width={16} className="cursor-pointer" />
                          </TooltipTrigger>
                          <TooltipContent className="p-2 bg-gray-400 rounded-xl">
                            <p>{suggestedLayers.find((s) => s.name === layer)?.reason || "No reason provided"}</p>
                          </TooltipContent>
                        </Tooltip>
                      </div>

                      <button onClick={() => handleLayerChange(category, layer, false)} className="p-1 rounded-md text-red-500">
                        <MinusCircle size={16} />
                      </button>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </TooltipProvider>
  );
};

export default LayerSelection;
