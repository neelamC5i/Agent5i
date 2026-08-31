import React, { useEffect, useState, useRef } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useToast } from "@/hooks/use-toast";
import { LLMConnection } from "./types";
import { addLLMConnection, editLLMConnection } from "@/app/services/profile";

interface AddEditConnectionModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSave: (connection: LLMConnection) => void;
  connection: LLMConnection | null;
  mode: "add" | "edit";
}

export const AddEditConnectionModal: React.FC<AddEditConnectionModalProps> = ({
  open,
  onOpenChange,
  onSave,
  connection,
  mode
}) => {
  const { toast } = useToast();
  const [formData, setFormData] = useState({
    name: "",
    provider: "openai",
    apiVersion: "",
    baseUrl: "",
    region: "",
    isActive: true,
    description: "",
    model_name: "" // Added model_name
  });

  // Add validation state to track errors
  const [validationErrors, setValidationErrors] = useState<{
    name?: string;
    provider?: string;
    apiVersion?: string;
    baseUrl?: string;
    model_name?: string;
  }>({});

  // Refs for focusing on error fields
  const nameInputRef = useRef<HTMLInputElement>(null);
  const providerSelectRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (mode === "edit" && connection) {
      setFormData({
        name: connection.name || "",
        provider: connection.provider || "",
        apiVersion: connection.api_version || "",
        baseUrl: connection.base_url || "",
        region: connection.region || "",
        isActive: connection.is_active !== undefined ? connection.is_active : true,
        description: connection.description || "",
        model_name: connection.model_name || "" // Added model_name
      });
    } else if (mode === "add") {
      setFormData({
        name: "",
        provider: "",
        apiVersion: "",
        baseUrl: "",
        region: "",
        isActive: true,
        description: "",
        model_name: "" // Added model_name
      });
    }
  }, [connection, mode, open]);

  const handleFormChange = (field: string, value: string | boolean) => {
    // Clear validation error when user types in the field
    if (field in validationErrors) {
      setValidationErrors((prev) => ({ ...prev, [field]: undefined }));
    }

    setFormData((prev) => ({
      ...prev,
      [field]: value
    }));
  };

  const handleSave = () => {
    // Reset validation errors
    const errors: {
      name?: string;
      provider?: string;
      apiVersion?: string;
      baseUrl?: string;
      model_name?: string;
    } = {};

    // Validate required fields
    if (!formData.name) errors.name = "Name is required";
    if (!formData.model_name) errors.model_name = "Model Name is required";
    if (!formData.provider) errors.provider = "Provider is required";
    if (!formData.apiVersion) errors.apiVersion = "Version is required";
    if (!formData.baseUrl) errors.baseUrl = "URL is required";

    // If there are errors, update state and focus on first error field
    if (Object.keys(errors).length > 0) {
      setValidationErrors(errors);

      // Focus on the first field with an error
      if (errors.name && nameInputRef.current) {
        nameInputRef.current.focus();
      } else if (errors.provider && providerSelectRef.current) {
        providerSelectRef.current.focus();
      }

      return;
    }

    if (mode === "add") {
      // Create request data for API
      const connectionData = {
        name: formData.name,
        provider: formData.provider,
        is_active: formData.isActive,
        ...(formData.apiVersion ? { api_version: formData.apiVersion } : {}),
        ...(formData.baseUrl ? { base_url: formData.baseUrl } : {}),
        ...(formData.region ? { region: formData.region } : {}),
        ...(formData.description ? { description: formData.description } : {}),
        ...(formData.model_name ? { model_name: formData.model_name } : {}) // Added model_name
      };

      addLLMConnection(connectionData)
        .then((data) => {
          onSave(data);
        })
        .catch((error) => {
          console.error("Error adding connection:", error);
          toast({
            title: "Error",
            description: `Failed to add connection. Please try again. `,
            variant: "destructive"
          });
        });
    } else if (mode === "edit" && connection) {
      const id = typeof connection.id === "string" ? parseInt(connection.id, 10) : connection.id;

      // Create connection data for edit API
      const connectionData = {
        name: formData.name,
        provider: formData.provider,
        is_active: formData.isActive,
        ...(formData.apiVersion ? { api_version: formData.apiVersion } : {}),
        ...(formData.baseUrl ? { base_url: formData.baseUrl } : {}),
        ...(formData.region ? { region: formData.region } : {}),
        ...(formData.description ? { description: formData.description } : {}),
        ...(formData.model_name ? { model_name: formData.model_name } : {}) // Added model_name
      };

      editLLMConnection(id, connectionData)
        .then((data) => {
          if (data?.status === "success" && data?.data) {
            onSave(data.data);
            onOpenChange(false);
          } else {
            throw new Error(data.message || "Failed to update connection");
          }
        })
        .catch((error) => {
          console.error("Error updating connection:", error);
          toast({
            title: "Error",
            description: error instanceof Error ? error.message : "Failed to update connection. Please try again.",
            variant: "destructive"
          });
        });
    }
  };

  const title = mode === "add" ? "Add LLM Connection" : "Edit LLM Connection";
  const description = mode === "add" ? "Connect to a new LLM API." : "Update your LLM API connection details.";
  const actionText = mode === "add" ? "Add Connection" : "Update Connection";

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:min-w-[625px]">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <div className="grid grid-cols-2 gap-4 py-4">
          <div className="space-y-2">
            <Label htmlFor="name">Name*</Label>
            <Input
              id="name"
              ref={nameInputRef}
              value={formData.name}
              onChange={(e) => handleFormChange("name", e.target.value)}
              className={validationErrors.name ? "border-red-500 focus-visible:ring-red-500" : ""}
            />
            {validationErrors.name && <p className="text-sm text-red-500">{validationErrors.name}</p>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="modelName">Model Name*</Label>
            <Input
              id="modelName"
              value={formData.model_name}
              onChange={(e) => handleFormChange("model_name", e.target.value)}
              className={validationErrors.model_name ? "border-red-500 focus-visible:ring-red-500" : ""}
            />
            {validationErrors.model_name && <p className="text-sm text-red-500">{validationErrors.model_name}</p>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="provider">Provider*</Label>
            <Select onValueChange={(value) => handleFormChange("provider", value)} value={formData.provider}>
              <SelectTrigger
                ref={providerSelectRef}
                className={validationErrors.provider ? "border-red-500 focus-visible:ring-red-500" : ""}
              >
                <SelectValue placeholder="Select a provider" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="gemini">Gemini</SelectItem>
                <SelectItem value="anthropic">Anthropic</SelectItem>
                <SelectItem value="azure_openai">Azure OpenAI</SelectItem>
                <SelectItem value="other">Other</SelectItem>
              </SelectContent>
            </Select>
            {validationErrors.provider && <p className="text-sm text-red-500">{validationErrors.provider}</p>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="apiVersion">API Version*</Label>
            <Input
              id="apiVersion"
              value={formData.apiVersion}
              onChange={(e) => handleFormChange("apiVersion", e.target.value)}
              className={validationErrors.apiVersion ? "border-red-500 focus-visible:ring-red-500" : ""}
            />
            {validationErrors.apiVersion && <p className="text-sm text-red-500">{validationErrors.apiVersion}</p>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="baseUrl">Base URL*</Label>
            <Input
              id="baseUrl"
              value={formData.baseUrl}
              onChange={(e) => handleFormChange("baseUrl", e.target.value)}
              className={validationErrors.baseUrl ? "border-red-500 focus-visible:ring-red-500" : ""}
            />
            {validationErrors.baseUrl && <p className="text-sm text-red-500">{validationErrors.baseUrl}</p>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="region">Region</Label>
            <Input id="region" value={formData.region} onChange={(e) => handleFormChange("region", e.target.value)} />
          </div>
          <div className="space-y-2">
            <Label htmlFor="description">Description</Label>
            <Input
              id="description"
              value={formData.description}
              onChange={(e) => handleFormChange("description", e.target.value)}
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="isActive">Active</Label>
            <Select
              onValueChange={(value) => handleFormChange("isActive", value === "true")}
              value={formData.isActive.toString()}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="true">Yes</SelectItem>
                <SelectItem value="false">No</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button onClick={handleSave}>{actionText}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
