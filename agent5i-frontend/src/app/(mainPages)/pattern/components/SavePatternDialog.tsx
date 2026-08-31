'use client';

import React, { useState, useEffect } from 'react';
import { useToast } from '@/hooks/use-toast';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { AgentPattern } from '../types';

interface SavePatternDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSave: (pattern: Partial<AgentPattern>) => Promise<void>;
  currentTemplate?: Partial<AgentPattern>;
  isSaving?: boolean;
}

const SavePatternDialog = ({ isOpen, onClose, onSave, currentTemplate, isSaving = false }: SavePatternDialogProps) => {
  const { toast } = useToast();
  const [name, setName] = useState(currentTemplate?.name || '');
  const [description, setDescription] = useState(currentTemplate?.description || '');
  const [status, setStatus] = useState<'active' | 'inactive' | 'draft'>(currentTemplate?.status || 'inactive');
  const [maxIterations, setMaxIterations] = useState(currentTemplate?.max_iterations || 15);

  // Update state when currentTemplate changes
  useEffect(() => {
    setName(currentTemplate?.name || '');
    setDescription(currentTemplate?.description || '');
    setStatus(currentTemplate?.status || 'inactive');
    setMaxIterations(currentTemplate?.max_iterations || 15);
  }, [currentTemplate]);

  // Also update state when dialog opens
  useEffect(() => {
    if (isOpen && currentTemplate) {
      setName(currentTemplate.name || '');
      setDescription(currentTemplate.description || '');
      setStatus(currentTemplate.status || 'inactive');
      setMaxIterations(currentTemplate.max_iterations || 15);
    }
  }, [isOpen, currentTemplate]);

  const handleSave = async () => {
    if (!name.trim()) {
      toast({
        title: "Validation Error",
        description: "Please enter a pattern name",
        variant: "destructive",
        duration: 3000
      });
      return;
    }

    await onSave({
      name: name.trim(),
      description: description.trim(),
      status,
      max_iterations: maxIterations,
    });
    
    onClose();
  };

  const handleClose = () => {
    // Reset form when closing
    setName(currentTemplate?.name || '');
    setDescription(currentTemplate?.description || '');
    setStatus(currentTemplate?.status || 'inactive');
    setMaxIterations(currentTemplate?.max_iterations || 15);
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Save Pattern</DialogTitle>
          <DialogDescription>
            Enter the pattern details to save your agent configuration.
          </DialogDescription>
        </DialogHeader>
        
        <div className="space-y-4 py-4">
          <div>
            <Label htmlFor="template-name">Pattern Name *</Label>
            <Input
              id="template-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Enter pattern name"
              className="mt-1"
            />
          </div>
          
          <div>
            <Label htmlFor="template-description">Description</Label>
            <Textarea
              id="template-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe what this pattern does"
              className="mt-1"
              rows={3}
            />
          </div>
          
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label htmlFor="template-status">Status</Label>
              <Select value={status} onValueChange={(value: 'active' | 'inactive' | 'draft') => setStatus(value)}>
                <SelectTrigger className="mt-1">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="draft">Draft</SelectItem>
                  <SelectItem value="inactive">Inactive</SelectItem>
                  <SelectItem value="active">Active</SelectItem>
                </SelectContent>
              </Select>
            </div>
            
            <div>
              <Label htmlFor="max-iterations">Max Iterations</Label>
              <Input
                id="max-iterations"
                type="number"
                min="1"
                max="100"
                value={maxIterations}
                onChange={(e) => setMaxIterations(parseInt(e.target.value) || 15)}
                placeholder="15"
                className="mt-1"
              />
            </div>
          </div>
        </div>
        
        <DialogFooter>
          <Button variant="outline" onClick={handleClose} disabled={isSaving}>
            Cancel
          </Button>
          <Button onClick={handleSave} disabled={isSaving}>
            {isSaving ? 'Saving...' : 'Save Pattern'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default SavePatternDialog;