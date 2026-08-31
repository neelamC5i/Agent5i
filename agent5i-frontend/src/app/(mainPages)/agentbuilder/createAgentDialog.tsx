"use client";
import React, { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useToast } from "@/hooks/use-toast";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ScrollArea } from "@/components/ui/scroll-area";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { createAgent, editAgent } from "@/app/services/agentbuilder";
import { uploadImageFile } from "@/app/services/uploadService";

import { cn } from "@/lib/utils";
import AgentEvaluation from "./agentEvaluation";
import { getToolsList, getMCPTools, getSkills } from "@/app/services/getToolsList";
import { cookieUtils } from "@/lib/cookieUtils";
import { listUserFiles } from "@/app/services/userFiles";
import { vaultFilePathsFromList, mergeFileNameDropdownValues } from "@/lib/vaultFileInput";

// Import tab components
import BasicInfoTab, { PendingImageData } from "./tabs/BasicInfoTab";
import InputsTab from "./tabs/InputsTab";
import RulesTab from "./tabs/RulesTab";
import OutputsTab from "./tabs/OutputsTab";
import ToolsTab from "./tabs/ToolsTab";
import SystemPromptTab from "./tabs/SystemPromptTab";

const CreateAgentDialog = ({ isOpen, setIsOpen, parsedData, setParsedData, setApiStatus, isEdit, apiStatus, agentsData }: any) => {
  const { toast } = useToast();

  const [submitting, setSubmitting] = useState(false);
  const [agentEvaluationOpen, setAgentEvaluationOpen] = useState(false);
  const [toolsList, setToolsList] = useState<any>([]);
  const [selectedTools, setSelectedTools] = useState<string[]>(parsedData?.tools || []);
  const [mcpToolsList, setMcpToolsList] = useState<any>([]);
  const [selectedMcpTools, setSelectedMcpTools] = useState<string[]>(parsedData?.mcp_tools || []);
  const [skillsList, setSkillsList] = useState<any>([]);
  const [selectedSkills, setSelectedSkills] = useState<string[]>(parsedData?.skills || []);
  const [llmConnections, setLlmConnections] = useState<string[]>([]);
  const [vaultFilePaths, setVaultFilePaths] = useState<string[]>([]);
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  const [showUnsavedChangesDialog, setShowUnsavedChangesDialog] = useState(false);
  const [pendingImage, setPendingImage] = useState<PendingImageData>({ file: null, previewUrl: '', type: 'none' });

  // Bind initial values from parsedData
  const [formData, setFormData] = useState({
    name: parsedData?.name || "",
    description: parsedData?.description || "",
    system_prompt: parsedData?.system_prompt || "",
    tools: parsedData?.tools || [],
    mcp_tools: parsedData?.mcp_tools || [],
    skills: parsedData?.skills || [],
    category: parsedData?.category || "",
    guardrails: parsedData?.guardrails || null,
    image_url: parsedData?.image_url || ""
  });

  // State for category management
  const [categories, setCategories] = useState<string[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>("");
  const [customCategory, setCustomCategory] = useState<string>("");

  // Guardrails state - only initialize from parsedData when editing existing agent
  const [inputGuardrailsEnabled, setInputGuardrailsEnabled] = useState(isEdit && parsedData?.guardrails?.input ? true : false);
  // const [outputGuardrailsEnabled, setOutputGuardrailsEnabled] = useState(parsedData?.guardrails?.output ? true : false);
  const [inputGuardrailEntries, setInputGuardrailEntries] = useState(isEdit && parsedData?.guardrails?.input ? parsedData.guardrails.input : []);
  // const [outputGuardrailEntries, setOutputGuardrailEntries] = useState(parsedData?.guardrails?.output || [{
  //   pii: true,
  //   pii_details: [{
  //     pii_type: "email",
  //     strategy: "redact"
  //   }]
  // }]);

  const piiTypes = [
    { value: "email", label: "Email addresses" },
    { value: "credit_card", label: "Credit card numbers" },
    { value: "ip", label: "IP addresses" },
    { value: "mac_address", label: "MAC addresses" },
    { value: "url", label: "URLs" }
  ];

  const strategies = [
    { value: "block", label: "Block - Raise exception when PII detected" },
    { value: "redact", label: "Redact - Replace with [REDACTED_TYPE]" },
    { value: "mask", label: "Mask - Partially mask PII" },
    { value: "hash", label: "Hash - Replace with deterministic hash" }
  ];

  useEffect(() => {
    const connections = cookieUtils.getJSON("llmConnections") || [];
    const connectionNames = connections.map((connection: any) => connection.name);
    setLlmConnections(connectionNames);

  }, []);

  useEffect(() => {
    listUserFiles()
      .then((files) => setVaultFilePaths(vaultFilePathsFromList(files)))
      .catch(() => setVaultFilePaths([]));
  }, []);

  const vaultToolsKey = useMemo(() => {
    const t = parsedData?.tools;
    if (!Array.isArray(t)) return "";
    return [...t].sort().join("\0");
  }, [parsedData?.tools]);

  useEffect(() => {
    setParsedData((prev: any) => {
      if (!prev?.input_params) return prev;
      const merged = mergeFileNameDropdownValues(prev.input_params, vaultFilePaths);
      if (merged === prev.input_params) return prev;
      return { ...prev, input_params: merged };
    });
  }, [vaultFilePaths, vaultToolsKey]);

  useEffect(() => {
    if (!parsedData?.input_params) return;

    // Check if we need to update
    const needsUpdate = parsedData.input_params.some((param: any) =>
      param.name === "model" &&
      (!param.values || param.values.join(',') !== llmConnections.join(','))
    ) || !parsedData.input_params.some((param: any) => param.name === "model");

    if (!needsUpdate) return;

    //updating logic here
    if (parsedData?.input_params) {
      const updatedParams = parsedData.input_params.map((param: any) => {
        if (param.name === "model") {
          return {
            ...param,
            values: llmConnections,
            // Preserve the existing selection if it exists
            input: param.input && llmConnections.includes(param.input) ? param.input : ""
          };
        }
        return param;
      });

      // If no model param exists but we have connections, add it
      const hasModelParam = updatedParams.some((param: any) => param.name === "model");

      if (!hasModelParam) {
        updatedParams.unshift({
          name: "model",
          input: "",
          title: "LLM Model",
          values: llmConnections,
          field_type: "dropdown"
        });
      }

      setParsedData((prev: any) => ({
        ...prev,
        input_params: updatedParams
      }));
    }
  }, [llmConnections, parsedData?.input_params]);

  useEffect(() => {
    getToolsList()
      .then((res) => {
        setToolsList(res);
      })
      .catch((err) => console.error(err));

    getMCPTools()
      .then((res) => {
        setMcpToolsList(res);
      })
      .catch((err) => console.error(err));

    getSkills()
      .then((res) => {
        setSkillsList(res);
      })
      .catch((err) => console.error(err));
  }, []);

  // Fetch existing categories from agents data
  useEffect(() => {
    // Extract categories from agentsData
    const categoriesFromAgentsData = agentsData?.map((category: any) => category.label) || [];
    setCategories(categoriesFromAgentsData);

    // Set initial category state after categories are loaded
    // console.log(parsedData);

    const initialCategory = parsedData?.category || "";
    if (initialCategory && !categoriesFromAgentsData.includes(initialCategory)) {
      // It's a custom category
      setSelectedCategory("custom");
      setCustomCategory(initialCategory);
      console.log(initialCategory);

    } else {
      // It's a predefined category or empty
      setSelectedCategory(initialCategory);
    }
  }, [parsedData?.category, agentsData]);

  // Reset guardrails and pending avatar when dialog opens for new agents
  useEffect(() => {
    if (isOpen && !isEdit) {
      setInputGuardrailsEnabled(false);
      setInputGuardrailEntries([]);
      setPendingImage({ file: null, previewUrl: '', type: 'none' });
    }
  }, [isOpen, isEdit]);

  // Update formData when parsedData changes
  useEffect(() => {
    if (parsedData) {
      setFormData({
        name: parsedData.name || "",
        description: parsedData.description || "",
        system_prompt: parsedData.system_prompt || "",
        tools: parsedData?.tools || [],
        mcp_tools: parsedData?.mcp_tools || [],
        skills: parsedData?.skills || [],
        category: parsedData?.category || "",
        guardrails: parsedData?.guardrails || null,
        image_url: parsedData?.image_url || ""
      });

      // Update guardrails state - only when editing existing agent
      if (isEdit && parsedData.guardrails) {
        if (parsedData.guardrails.input) {
          setInputGuardrailsEnabled(true);
          setInputGuardrailEntries(parsedData.guardrails.input);
        } else {
          setInputGuardrailsEnabled(false);
          setInputGuardrailEntries([]);
        }
        // if (parsedData.guardrails.output) {
        //   setOutputGuardrailsEnabled(true);
        //   setOutputGuardrailEntries(parsedData.guardrails.output);
        // }
      }

      // Check if the category is one of the predefined categories
      const categoryValue = parsedData?.category || "";
      if (categoryValue && !categories.includes(categoryValue)) {
        // It's a custom category
        setSelectedCategory("custom");
        setCustomCategory(categoryValue);
      } else {
        // It's a predefined category
        setSelectedCategory(categoryValue);
        setCustomCategory("");
      }

      setSelectedTools(parsedData?.tools);
      setSelectedMcpTools(parsedData?.mcp_tools || []);
      setSelectedSkills(parsedData?.skills || []);
    }
  }, [parsedData, categories]);


  // Handle input field changes
  const handleChange = (e: any) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    setParsedData((prev: any) => ({ ...prev, [name]: value }));
    setHasUnsavedChanges(true);
  };

  // Handle system prompt updates
  const handleSystemPromptChange = (value: string) => {
    setFormData((prev) => ({ ...prev, system_prompt: value }));
    setParsedData((prev: any) => ({ ...prev, system_prompt: value }));
    setHasUnsavedChanges(true);
  };

  // Handle pending image change (no upload yet, just store locally)
  const handlePendingImageChange = (data: PendingImageData) => {
    setPendingImage(data);
    setHasUnsavedChanges(true);
    if (data.type === 'none') {
      // User removed the image
      setFormData((prev) => ({ ...prev, image_url: '' }));
      setParsedData((prev: any) => ({ ...prev, image_url: '' }));
    }
  };

  // Upload pending image after agent is created/edited (blob_name is set by upload_image API)
  const uploadPendingImage = async (agentId: string, image: PendingImageData): Promise<void> => {
    if (!image.file || image.type === 'none') return;
    try {
      await uploadImageFile(image.file, agentId);
    } catch (error) {
      console.error('Image upload error:', error);
      toast({
        title: "Image Upload Failed",
        description: "Agent was saved but image upload failed. You can try uploading again by editing the agent.",
        variant: "destructive",
        duration: 4000
      });
    }
  };

  // Guardrails handlers
  const handleInputGuardrailsToggle = (enabled: boolean) => {
    setInputGuardrailsEnabled(enabled);
    
    // Handle immediate update for when disabled
    if (!enabled) {
      // When disabling, immediately clear guardrails from parsedData
      setParsedData((prev: any) => {
        const newGuardrails = { ...prev.guardrails };
        delete newGuardrails?.input;
        return {
          ...prev,
          guardrails: Object.keys(newGuardrails || {}).length > 0 ? newGuardrails : null
        };
      });
    } else {
      // When enabling, update after state change
      setTimeout(() => updateGuardrailsInParsedData(), 0);
    }
    
    setHasUnsavedChanges(true);
  };

  // const handleOutputGuardrailsToggle = (enabled: boolean) => {
  //   setOutputGuardrailsEnabled(enabled);
  //   updateGuardrailsInParsedData();
  //   setHasUnsavedChanges(true);
  // };

  const handleCategoryChange = (value: string) => {
    setSelectedCategory(value);
    if (value !== "custom") {
      setCustomCategory("");
      const categoryToSet = value;
      setFormData((prev) => ({ ...prev, category: categoryToSet }));
      setParsedData((prev: any) => ({ ...prev, category: categoryToSet }));
      setHasUnsavedChanges(true);
    }
  };

  const updateGuardrailsInParsedData = () => {
    setParsedData((prev: any) => {
      const guardrailsData: any = { ...prev.guardrails };
      
      if (inputGuardrailsEnabled && inputGuardrailEntries.length > 0) {
        guardrailsData.input = inputGuardrailEntries;
      } else if (!inputGuardrailsEnabled) {
        delete guardrailsData.input;
      }
      
      // if (outputGuardrailsEnabled && outputGuardrailEntries.length > 0) {
      //   guardrailsData.output = outputGuardrailEntries;
      // }
      
      return {
        ...prev,
        guardrails: Object.keys(guardrailsData).length > 0 ? guardrailsData : null
      };
    });
  };

  const addGuardrailEntry = (type: 'input' | 'output') => {
    const newEntry = {
      pii: true,
      pii_details: [{
        pii_type: "email",
        strategy: "redact"
      }],
      pii_custom_details: []
    };
    
    if (type === 'input') {
      const updatedEntries = [...inputGuardrailEntries, newEntry];
      setInputGuardrailEntries(updatedEntries);
    } else {
      // const updatedEntries = [...outputGuardrailEntries, newEntry];
      // setOutputGuardrailEntries(updatedEntries);
    }
    
    setTimeout(() => updateGuardrailsInParsedData(), 0);
    setHasUnsavedChanges(true);
  };

  const removeGuardrailEntry = (type: 'input' | 'output', entryIndex: number) => {
    if (type === 'input') {
      const updatedEntries = inputGuardrailEntries.filter((_:any, index:number) => index !== entryIndex);
      setInputGuardrailEntries(updatedEntries);
      
      // Immediately update parsedData with the new entries
      setParsedData((prev: any) => {
        const guardrailsData: any = { ...prev.guardrails };
        
        if (inputGuardrailsEnabled && updatedEntries.length > 0) {
          guardrailsData.input = updatedEntries;
        } else {
          delete guardrailsData.input;
        }
        
        return {
          ...prev,
          guardrails: Object.keys(guardrailsData).length > 0 ? guardrailsData : null
        };
      });
    } else {
      // const updatedEntries = outputGuardrailEntries.filter((_, index) => index !== entryIndex);
      // setOutputGuardrailEntries(updatedEntries);
    }
    
    setHasUnsavedChanges(true);
  };

  const addPiiDetail = (type: 'input' | 'output', entryIndex: number) => {
    if (type === 'input') {
      const currentEntry = inputGuardrailEntries[entryIndex];
      const usedPiiTypes = currentEntry.pii_details.map((detail: any) => detail.pii_type);
      
      // Find first unused PII type
      const availablePiiType = piiTypes.find(piiType => !usedPiiTypes.includes(piiType.value));
      
      // If no available type, don't add (this should be prevented by disabled button)
      if (!availablePiiType) return;
      
      const newDetail = {
        pii_type: availablePiiType.value,
        strategy: "redact"
      };
      
      const updatedEntries = [...inputGuardrailEntries];
      updatedEntries[entryIndex].pii_details.push(newDetail);
      setInputGuardrailEntries(updatedEntries);
      
      // Immediately update parsedData with the new entries
      setParsedData((prev: any) => {
        const guardrailsData: any = { ...prev.guardrails };
        
        if (inputGuardrailsEnabled && updatedEntries.length > 0) {
          guardrailsData.input = updatedEntries;
        }
        
        return {
          ...prev,
          guardrails: Object.keys(guardrailsData).length > 0 ? guardrailsData : null
        };
      });
    } else {
      // const updatedEntries = [...outputGuardrailEntries];
      // updatedEntries[entryIndex].pii_details.push(newDetail);
      // setOutputGuardrailEntries(updatedEntries);
    }
    
    setHasUnsavedChanges(true);
  };

  const removePiiDetail = (type: 'input' | 'output', entryIndex: number, detailIndex: number) => {
    if (type === 'input') {
      const updatedEntries = [...inputGuardrailEntries];
      updatedEntries[entryIndex].pii_details = updatedEntries[entryIndex].pii_details.filter((_:any, index:number) => index !== detailIndex);
      setInputGuardrailEntries(updatedEntries);
      
      // Immediately update parsedData with the new entries
      setParsedData((prev: any) => {
        const guardrailsData: any = { ...prev.guardrails };
        
        if (inputGuardrailsEnabled && updatedEntries.length > 0) {
          guardrailsData.input = updatedEntries;
        } else if (updatedEntries.length === 0) {
          delete guardrailsData.input;
        }
        
        return {
          ...prev,
          guardrails: Object.keys(guardrailsData).length > 0 ? guardrailsData : null
        };
      });
    } else {
      // const updatedEntries = [...outputGuardrailEntries];
      // updatedEntries[entryIndex].pii_details = updatedEntries[entryIndex].pii_details.filter((_, index) => index !== detailIndex);
      // setOutputGuardrailEntries(updatedEntries);
    }
    
    setHasUnsavedChanges(true);
  };

  const updatePiiDetail = (type: 'input' | 'output', entryIndex: number, detailIndex: number, field: string, value: string) => {
    if (type === 'input') {
      const updatedEntries = [...inputGuardrailEntries];
      updatedEntries[entryIndex].pii_details[detailIndex][field] = value;
      setInputGuardrailEntries(updatedEntries);
      
      // Immediately update parsedData with the new entries
      setParsedData((prev: any) => {
        const guardrailsData: any = { ...prev.guardrails };
        
        if (inputGuardrailsEnabled && updatedEntries.length > 0) {
          guardrailsData.input = updatedEntries;
        }
        
        return {
          ...prev,
          guardrails: Object.keys(guardrailsData).length > 0 ? guardrailsData : null
        };
      });
    } else {
      // const updatedEntries = [...outputGuardrailEntries];
      // updatedEntries[entryIndex].pii_details[detailIndex][field] = value;
      // setOutputGuardrailEntries(updatedEntries);
    }
    
    setHasUnsavedChanges(true);
  };

  // Custom Guardrail Functions
  const addCustomDetail = (type: 'input' | 'output', entryIndex: number) => {
    if (type === 'input') {
      const newCustomDetail = {
        type: "",
        pattern: "",
        strategy: "redact"
      };
      
      const updatedEntries = [...inputGuardrailEntries];
      if (!updatedEntries[entryIndex].pii_custom_details) {
        updatedEntries[entryIndex].pii_custom_details = [];
      }
      updatedEntries[entryIndex].pii_custom_details.push(newCustomDetail);
      setInputGuardrailEntries(updatedEntries);
      
      // Immediately update parsedData
      setParsedData((prev: any) => {
        const guardrailsData: any = { ...prev.guardrails };
        
        if (inputGuardrailsEnabled && updatedEntries.length > 0) {
          guardrailsData.input = updatedEntries;
        }
        
        return {
          ...prev,
          guardrails: Object.keys(guardrailsData).length > 0 ? guardrailsData : null
        };
      });
    }
    
    setHasUnsavedChanges(true);
  };

  const removeCustomDetail = (type: 'input' | 'output', entryIndex: number, detailIndex: number) => {
    if (type === 'input') {
      const updatedEntries = [...inputGuardrailEntries];
      updatedEntries[entryIndex].pii_custom_details = updatedEntries[entryIndex].pii_custom_details?.filter((_:any, index:number) => index !== detailIndex) || [];
      setInputGuardrailEntries(updatedEntries);
      
      // Immediately update parsedData
      setParsedData((prev: any) => {
        const guardrailsData: any = { ...prev.guardrails };
        
        if (inputGuardrailsEnabled && updatedEntries.length > 0) {
          guardrailsData.input = updatedEntries;
        }
        
        return {
          ...prev,
          guardrails: Object.keys(guardrailsData).length > 0 ? guardrailsData : null
        };
      });
    }
    
    setHasUnsavedChanges(true);
  };

  const updateCustomDetail = (type: 'input' | 'output', entryIndex: number, detailIndex: number, field: string, value: string) => {
    if (type === 'input') {
      const updatedEntries = [...inputGuardrailEntries];
      if (!updatedEntries[entryIndex].pii_custom_details) {
        updatedEntries[entryIndex].pii_custom_details = [];
      }
      updatedEntries[entryIndex].pii_custom_details[detailIndex][field] = value;
      setInputGuardrailEntries(updatedEntries);
      
      // Immediately update parsedData
      setParsedData((prev: any) => {
        const guardrailsData: any = { ...prev.guardrails };
        
        if (inputGuardrailsEnabled && updatedEntries.length > 0) {
          guardrailsData.input = updatedEntries;
        }
        
        return {
          ...prev,
          guardrails: Object.keys(guardrailsData).length > 0 ? guardrailsData : null
        };
      });
    }
    
    setHasUnsavedChanges(true);
  };

  // Handle input field changes inside input_params
  const handleInputChange = (name: string, value: any) => {
    setParsedData((prev: any) => ({
      ...prev,
      input_params: prev.input_params.map((param: any) => (param.name === name ? { ...param, input: value } : param))
    }));
    setHasUnsavedChanges(true);
  };

  // Handle custom category input
  // const handleCustomCategoryChange = (value: string) => {
  //   setCustomCategory(value);
  //   // Keep selectedCategory as "custom" to maintain the input field visibility
  //   // Update form data and parsedData with the custom category value
  //   setFormData((prev) => ({ ...prev, category: value }));
  //   setParsedData((prev: any) => ({ ...prev, category: value }));
  //   setHasUnsavedChanges(true);
  // };

  const ensurePendingImageReady = (): boolean => {
    if (pendingImage.isProcessing) {
      toast({
        title: "Icon is still loading",
        description: "Please wait a moment for the selected icon to finish preparing.",
        variant: "destructive",
        duration: 2000,
      });
      return false;
    }
    if (pendingImage.type !== 'none' && pendingImage.previewUrl && !pendingImage.file) {
      toast({
        title: "Icon not ready",
        description: "The selected icon could not be prepared. Please choose it again or upload an image.",
        variant: "destructive",
        duration: 2000,
      });
      return false;
    }
    return true;
  };

  // Submit form
  const handleSubmit = async () => {
    if (!formData.name.trim()) {
      toast({
        title: "Name is required",
        description: "Please enter Agent name",
        variant: "destructive",
        duration: 2000
      });
      return;
    }
    if (!ensurePendingImageReady()) {
      return;
    }

    const imageToUpload = pendingImage;
    const updatedPayload = {
      ...parsedData,
      name: formData.name,
      description: formData.description,
      system_prompt: formData.system_prompt,
      tools: selectedTools,
      mcp_tools: selectedMcpTools,
      use_mcp_tools: selectedMcpTools.length > 0,
      skills: selectedSkills,
      category: selectedCategory === "custom" ? customCategory : selectedCategory,
      image_url: formData.image_url
    };
    setSubmitting(true);

    try {
      const response = await createAgent(JSON.stringify(updatedPayload));
      if (response.ok) {
        const responseData = await response.json();
        const agentId = responseData?.id || responseData?.data?.id;

        if (agentId && imageToUpload.file && imageToUpload.type !== 'none') {
          await uploadPendingImage(String(agentId), imageToUpload);
        }

        setSubmitting(false);
        toast({
          title: "Agent Created Successfully",
          description: "The Agent has been Created successfully.",
          variant: "success",
          duration: 2000
        });
        setApiStatus(!apiStatus);
        setIsOpen(false);
      } else {
        setSubmitting(false);
        toast({
          title: "Failed to create",
          description: "There was an error creating the Agent.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      setSubmitting(false);
      toast({
        title: "Failed to create",
        description: "There was an error creating the Agent.",
        variant: "destructive",
        duration: 2000
      });
    }
  };
  const handleDelete = (index: number) => {
    setParsedData((prev: any) => ({
      ...prev,
      output_params: prev.output_params.filter((_: any, i: number) => i !== index)
    }));
    setHasUnsavedChanges(true);
  };
  // const handleDeleteRule = (index: number) => {
  //   setParsedData((prev: any) => ({
  //     ...prev,
  //     rules: prev.rules.filter((_: any, i: number) => i !== index)
  //   }));
  //   setHasUnsavedChanges(true);
  // };
  const handleEdit = async () => {
    if (!formData.name.trim()) {
      toast({
        title: "Name is required",
        description: "Please enter Agent name",
        variant: "destructive",
        duration: 2000
      });
      return;
    }
    if (!ensurePendingImageReady()) {
      return;
    }

    setSubmitting(true);
    const imageToUpload = pendingImage;
    const payload = JSON.stringify({
      ...parsedData,
      name: formData.name,
      description: formData.description,
      system_prompt: formData.system_prompt,
      tools: selectedTools,
      mcp_tools: selectedMcpTools,
      use_mcp_tools: selectedMcpTools.length > 0,
      skills: selectedSkills,
      category: selectedCategory === "custom" ? customCategory : selectedCategory,
      image_url: formData.image_url
    });
    const id = parsedData?.id;

    try {
      const response = await editAgent(payload, id);

      if (response.ok) {
        if (id && imageToUpload.file && imageToUpload.type !== 'none') {
          await uploadPendingImage(String(id), imageToUpload);
        }

        setApiStatus(true);
        toast({
          title: "Agent updated",
          description: "The agent has been updated successfully.",
          variant: "success",
          duration: 2000
        });
        setApiStatus(!apiStatus);
        setSubmitting(false);
        setIsOpen(false);
      }
    } catch (error) {
      console.error("Error saving agent:", error);
      setSubmitting(false);

      toast({
        title: "Failed to update",
        description: "There was an error updating the agent.",
        variant: "destructive",
        duration: 2000
      });
    }
  };

  // Custom close handler to check for unsaved changes
  const handleCloseRequest = () => {
    if (hasUnsavedChanges) {
      setShowUnsavedChangesDialog(true);
    } else {
      setIsOpen(false);
    }
  };

  // Handle confirmed close action
  const handleConfirmClose = () => {
    // First close the alert dialog
    setShowUnsavedChangesDialog(false);

    // Use setTimeout to ensure the alert dialog closes completely first
    setTimeout(() => {
      // Reset unsaved changes flag
      setHasUnsavedChanges(false);
      // Then close the main dialog
      setIsOpen(false);
    }, 100);
  };

  return (
    <>

      <Dialog open={isOpen} onOpenChange={handleCloseRequest}>
        <DialogContent className="w-[980px] max-w-[2xl]" onPointerDownOutside={(e) => hasUnsavedChanges && e.preventDefault()}>
          <DialogHeader className="h-8">
            <DialogTitle className="mb-0 text-xl ">{isEdit ? "Edit Agent" : "Create Agent"}</DialogTitle>
          </DialogHeader>

          <Tabs defaultValue="setting" className="w-full">
            <TabsList className="grid w-full grid-cols-6 h-16 p-2">
              <TabsTrigger
                value="setting"
                className=" font-semibold py-3 data-[state=active]:bg-primary data-[state=active]:rounded-xl data-[state=active]:text-primary-foreground"
              >
                Setting
              </TabsTrigger>
              <TabsTrigger
                value="propmpt"
                className=" font-semibold py-3 data-[state=active]:bg-primary data-[state=active]:rounded-xl data-[state=active]:text-primary-foreground"
              >
                System Prompt
              </TabsTrigger>
              <TabsTrigger
                value="tools"
                className=" font-semibold py-3 data-[state=active]:bg-primary data-[state=active]:rounded-xl data-[state=active]:text-primary-foreground"
              >
                Tools
              </TabsTrigger>
              <TabsTrigger
                value="Inputs"
                className="font-semibold py-3 data-[state=active]:bg-primary data-[state=active]:rounded-xl data-[state=active]:text-primary-foreground"
              >
                User Input
              </TabsTrigger>
              <TabsTrigger
                value="Rules"
                className="font-semibold py-3 data-[state=active]:bg-primary data-[state=active]:rounded-xl data-[state=active]:text-primary-foreground"
              >
                Rules
              </TabsTrigger>
              <TabsTrigger
                value="Outputs"
                className="font-semibold py-3 data-[state=active]:bg-primary data-[state=active]:rounded-xl data-[state=active]:text-primary-foreground"
              >
                Output Structure
              </TabsTrigger>
            </TabsList>
            <ScrollArea className="h-[400px] mr-4 p-4">
              {/* Settings Tab */}
              <TabsContent value="setting">
                <BasicInfoTab
                  formData={formData}
                  handleChange={handleChange}
                  onPendingImageChange={handlePendingImageChange}
                  categories={categories}
                  selectedCategory={selectedCategory}
                  customCategory={customCategory}
                  setCustomCategory={setCustomCategory}
                  handleCategoryChange={handleCategoryChange}
                  imageProcessing={pendingImage.isProcessing}
                />
              </TabsContent>

              {/* System Prompt Tab */}
              <TabsContent value="propmpt">
                <SystemPromptTab
                  formData={formData}
                  handleSystemPromptChange={handleSystemPromptChange}
                />
              </TabsContent>

              {/* Tools Tab */}
              <TabsContent value="tools">
                <ToolsTab
                  toolsList={toolsList}
                  selectedTools={selectedTools}
                  setSelectedTools={setSelectedTools}
                  mcpToolsList={mcpToolsList}
                  selectedMcpTools={selectedMcpTools}
                  setSelectedMcpTools={setSelectedMcpTools}
                  skillsList={skillsList}
                  selectedSkills={selectedSkills}
                  setSelectedSkills={setSelectedSkills}
                  // parsedData={parsedData}
                  setParsedData={setParsedData}
                  setHasUnsavedChanges={setHasUnsavedChanges}
                />
              </TabsContent>

              {/* Inputs Tab */}
              <TabsContent value="Inputs">
                <InputsTab
                  parsedData={parsedData}
                  setParsedData={setParsedData}
                  setHasUnsavedChanges={setHasUnsavedChanges}
                  handleInputChange={handleInputChange}
                  inputGuardrailsEnabled={inputGuardrailsEnabled}
                  inputGuardrailEntries={inputGuardrailEntries}
                  piiTypes={piiTypes}
                  strategies={strategies}
                  handleInputGuardrailsToggle={handleInputGuardrailsToggle}
                  addGuardrailEntry={addGuardrailEntry}
                  removeGuardrailEntry={removeGuardrailEntry}
                  addPiiDetail={addPiiDetail}
                  removePiiDetail={removePiiDetail}
                  updatePiiDetail={updatePiiDetail}
                  addCustomDetail={addCustomDetail}
                  removeCustomDetail={removeCustomDetail}
                  updateCustomDetail={updateCustomDetail}
                />
              </TabsContent>

              {/* Rules Tab */}
              <TabsContent value="Rules">
                <RulesTab
                  parsedData={parsedData}
                  setParsedData={setParsedData}
                />
              </TabsContent>

              {/* Outputs Tab */}
              <TabsContent value="Outputs">
                <OutputsTab
                  parsedData={parsedData}
                  setParsedData={setParsedData}
                  handleDelete={handleDelete}
                  // outputGuardrailsEnabled={outputGuardrailsEnabled}
                  // outputGuardrailEntries={outputGuardrailEntries}
                  // piiTypes={piiTypes}
                  // strategies={strategies}
                  // // handleOutputGuardrailsToggle={handleOutputGuardrailsToggle}
                  // addGuardrailEntry={addGuardrailEntry}
                  // removeGuardrailEntry={removeGuardrailEntry}
                  // addPiiDetail={addPiiDetail}
                  // removePiiDetail={removePiiDetail}
                  // updatePiiDetail={updatePiiDetail}
                />
              </TabsContent>
            </ScrollArea>
          </Tabs>

          <DialogFooter>
            <Button onClick={() => setAgentEvaluationOpen(true)} className="w-40">
              Evaluate
            </Button>
            {isEdit ? (
              <Button onClick={handleEdit} className="w-40" disabled={submitting || pendingImage.isProcessing}>
                {submitting && (
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="24"
                    height="24"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className={cn("animate-spin mr-2")}
                  >
                    <path d="M21 12a9 9 0 1 1-6.219-8.56" />
                  </svg>
                )}
                {submitting ? "Saving..." : "Save"}
              </Button>
            ) : (
              <Button onClick={handleSubmit} className="w-40" disabled={submitting || pendingImage.isProcessing}>
                {submitting && (
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    width="24"
                    height="24"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className={cn("animate-spin mr-2")}
                  >
                    <path d="M21 12a9 9 0 1 1-6.219-8.56" />
                  </svg>
                )}
                {submitting ? "Creating..." : "Create"}
              </Button>
            )}
          </DialogFooter>
        </DialogContent>

        <AgentEvaluation agentEvaluationOpen={agentEvaluationOpen} setAgentEvaluationOpen={setAgentEvaluationOpen} />
      </Dialog>

      {/* Unsaved Changes Warning Dialog */}
      <AlertDialog open={showUnsavedChangesDialog} onOpenChange={setShowUnsavedChangesDialog}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Unsaved Changes</AlertDialogTitle>
            <AlertDialogDescription>
              You have unsaved changes. Are you sure you want to close this dialog? Your changes will be lost.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={handleConfirmClose}>Discard Changes</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>


  );
};

export default CreateAgentDialog;
