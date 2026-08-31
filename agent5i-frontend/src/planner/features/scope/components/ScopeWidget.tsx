"use client";

import { useState, useEffect, useRef, KeyboardEvent } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X } from 'lucide-react';

interface ScopeWidgetProps {
  departments?: string[];
  initialBrands?: string[];
  initialSites?: string[];
  onBrandsChange?: (brands: string[]) => void;
  onSitesChange?: (sites: string[]) => void;
  className?: string;
}

interface EditingTag {
  type: 'brands' | 'sites';
  index: number;
  value: string;
}

const normalizeTag = (text: string): string => {
  return text
    .trim()
    .replace(/\s+/g, ' ')
    .replace(/^[^\w]+|[^\w]+$/g, '');
};

const isDuplicate = (tag: string, existing: string[]): boolean => {
  const normalized = tag.toLowerCase();
  return existing.some(t => t.toLowerCase() === normalized);
};

const validateTag = (tag: string): { valid: boolean; error?: string } => {
  if (tag.length === 0) {
    return { valid: false, error: 'Tag cannot be empty' };
  }
  if (tag.length > 80) {
    return { valid: false, error: 'Tag must be 80 characters or less' };
  }
  return { valid: true };
};

export function ScopeWidget({
  departments = [],
  initialBrands = [],
  initialSites = [],
  onBrandsChange,
  onSitesChange,
  className = '',
}: ScopeWidgetProps) {
  const [brands, setBrands] = useState<string[]>(initialBrands);
  const [sites, setSites] = useState<string[]>(initialSites);
  const [brandInput, setBrandInput] = useState('');
  const [siteInput, setSiteInput] = useState('');
  const [editingTag, setEditingTag] = useState<EditingTag | null>(null);
  const [brandError, setBrandError] = useState<string | null>(null);
  const [siteError, setSiteError] = useState<string | null>(null);

  const brandInputRef = useRef<HTMLInputElement>(null);
  const siteInputRef = useRef<HTMLInputElement>(null);
  const editInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    onBrandsChange?.(brands);
  }, [brands, onBrandsChange]);

  useEffect(() => {
    onSitesChange?.(sites);
  }, [sites, onSitesChange]);

  useEffect(() => {
    if (editingTag && editInputRef.current) {
      editInputRef.current.focus();
      editInputRef.current.select();
    }
  }, [editingTag]);

  const addTag = (type: 'brands' | 'sites', input: string) => {
    const normalized = normalizeTag(input);
    const validation = validateTag(normalized);

    if (!validation.valid) {
      if (type === 'brands') {
        setBrandError(validation.error || null);
      } else {
        setSiteError(validation.error || null);
      }
      return;
    }

    const currentList = type === 'brands' ? brands : sites;
    
    if (isDuplicate(normalized, currentList)) {
      if (type === 'brands') {
        setBrandError('Brand already exists');
      } else {
        setSiteError('Site already exists');
      }
      return;
    }

    if (type === 'brands') {
      setBrands([...brands, normalized]);
      setBrandInput('');
      setBrandError(null);
    } else {
      setSites([...sites, normalized]);
      setSiteInput('');
      setSiteError(null);
    }
  };

  const removeTag = (type: 'brands' | 'sites', index: number) => {
    if (editingTag && editingTag.type === type && editingTag.index === index) {
      setEditingTag(null);
    }

    if (type === 'brands') {
      const newBrands = brands.filter((_, i) => i !== index);
      setBrands(newBrands);
    } else {
      const newSites = sites.filter((_, i) => i !== index);
      setSites(newSites);
    }
  };

  const startEditing = (type: 'brands' | 'sites', index: number) => {
    const value = type === 'brands' ? brands[index] : sites[index];
    setEditingTag({ type, index, value });
  };

  const commitEdit = () => {
    if (!editingTag) return;

    const normalized = normalizeTag(editingTag.value);
    const validation = validateTag(normalized);

    if (!validation.valid) {
      setEditingTag(null);
      return;
    }

    const currentList = editingTag.type === 'brands' ? brands : sites;
    const otherTags = currentList.filter((_, i) => i !== editingTag.index);

    if (isDuplicate(normalized, otherTags)) {
      setEditingTag(null);
      return;
    }

    if (editingTag.type === 'brands') {
      const newBrands = [...brands];
      newBrands[editingTag.index] = normalized;
      setBrands(newBrands);
    } else {
      const newSites = [...sites];
      newSites[editingTag.index] = normalized;
      setSites(newSites);
    }

    setEditingTag(null);
  };

  const cancelEdit = () => {
    setEditingTag(null);
  };

  const handleInputKeyDown = (
    e: KeyboardEvent<HTMLInputElement>,
    type: 'brands' | 'sites',
    input: string
  ) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      addTag(type, input);
    } else if (e.key === 'Backspace' && input === '') {
      e.preventDefault();
      const currentList = type === 'brands' ? brands : sites;
      if (currentList.length > 0) {
        removeTag(type, currentList.length - 1);
      }
    }
  };

  const handleEditKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      commitEdit();
    } else if (e.key === 'Escape') {
      e.preventDefault();
      cancelEdit();
    }
  };

  const renderTag = (
    tag: string,
    type: 'brands' | 'sites',
    index: number,
    size: 'normal' | 'small' = 'normal'
  ) => {
    const isEditing = editingTag?.type === type && editingTag?.index === index;

    if (isEditing) {
      return (
        <input
          ref={editInputRef}
          type="text"
          value={editingTag.value}
          onChange={(e) => setEditingTag({ ...editingTag, value: e.target.value })}
          onKeyDown={handleEditKeyDown}
          onBlur={commitEdit}
          className={`${
            size === 'small' ? 'px-2 py-0.5 text-xs' : 'px-3 py-1.5 text-sm'
          } rounded-full border border-primary-500 bg-white focus:outline-none focus:ring-2 focus:ring-primary-500`}
          style={{ minWidth: '80px', maxWidth: '200px' }}
        />
      );
    }

    return (
      <motion.button
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.8 }}
        transition={{ duration: 0.2 }}
        type="button"
        onClick={() => size === 'normal' && startEditing(type, index)}
        className={`${
          size === 'small' ? 'px-2 py-0.5 text-xs' : 'px-3 py-1.5 text-sm'
        } inline-flex items-center gap-1.5 rounded-full backdrop-blur-sm bg-white/80 border border-gray-200/50 text-gray-700 hover:bg-primary-50 hover:border-primary-300 transition-all ${
          size === 'normal' ? 'cursor-pointer' : ''
        }`}
      >
        <span className="font-medium">{tag}</span>
        <X
          className={`${size === 'small' ? 'w-3 h-3' : 'w-4 h-4'} hover:text-error-500 cursor-pointer`}
          onClick={(e) => {
            e.stopPropagation();
            removeTag(type, index);
          }}
        />
      </motion.button>
    );
  };

  return (
    <div className={`flex flex-col lg:flex-row gap-6 ${className}`}>
      {/* Left: Tag Inputs */}
      <div className="flex-1 space-y-6">
        {/* Brands */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Brands
          </label>
          <div className="space-y-2">
            <div className="flex flex-wrap gap-2 min-h-[42px] p-3 bg-white rounded-lg border border-gray-200">
              <AnimatePresence mode="popLayout">
                {brands.map((brand, index) => (
                  <div key={`brand-${index}-${brand}`}>
                    {renderTag(brand, 'brands', index, 'normal')}
                  </div>
                ))}
              </AnimatePresence>
              <input
                ref={brandInputRef}
                type="text"
                value={brandInput}
                onChange={(e) => {
                  setBrandInput(e.target.value);
                  setBrandError(null);
                }}
                onKeyDown={(e) => handleInputKeyDown(e, 'brands', brandInput)}
                className="flex-1 min-w-[200px] outline-none text-sm placeholder-gray-400"
                placeholder={brands.length === 0 ? 'Enter brand name and press Enter or comma' : 'Add another brand...'}
              />
            </div>
            {brandError && (
              <p className="text-xs text-error-500">{brandError}</p>
            )}
            <p className="text-xs text-gray-500">
              Press Enter or comma to add. Click a tag to edit. Max 80 characters.
            </p>
          </div>
        </div>

        {/* Sites */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Sites
          </label>
          <div className="space-y-2">
            <div className="flex flex-wrap gap-2 min-h-[42px] p-3 bg-white rounded-lg border border-gray-200">
              <AnimatePresence mode="popLayout">
                {sites.map((site, index) => (
                  <div key={`site-${index}-${site}`}>
                    {renderTag(site, 'sites', index, 'normal')}
                  </div>
                ))}
              </AnimatePresence>
              <input
                ref={siteInputRef}
                type="text"
                value={siteInput}
                onChange={(e) => {
                  setSiteInput(e.target.value);
                  setSiteError(null);
                }}
                onKeyDown={(e) => handleInputKeyDown(e, 'sites', siteInput)}
                className="flex-1 min-w-[200px] outline-none text-sm placeholder-gray-400"
                placeholder={sites.length === 0 ? 'Enter site/location name and press Enter or comma' : 'Add another site...'}
              />
            </div>
            {siteError && (
              <p className="text-xs text-error-500">{siteError}</p>
            )}
            <p className="text-xs text-gray-500">
              Press Enter or comma to add. Click a tag to edit. Max 80 characters.
            </p>
          </div>
        </div>
      </div>

      {/* Right: Scope Summary */}
      <div className="lg:w-80 w-full">
        <div className="bg-white rounded-xl border border-gray-200 shadow-md p-4 lg:sticky lg:top-4">
          <h3 className="text-sm font-semibold text-gray-950 mb-4">Scope Summary</h3>

          {/* Departments (Read-only) */}
          <div className="mb-4">
            <p className="text-xs font-medium text-gray-600 mb-2">Departments</p>
            {departments.length > 0 ? (
              <div className="flex flex-wrap gap-1.5 max-h-32 overflow-y-auto">
                {departments.map((dept) => (
                  <span
                    key={dept}
                    className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-700 border border-gray-200"
                  >
                    {dept}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-xs text-gray-400 italic">No departments added</p>
            )}
          </div>

          {/* Brands */}
          <div className="mb-4">
            <p className="text-xs font-medium text-gray-600 mb-2">
              Brands ({brands.length})
            </p>
            {brands.length > 0 ? (
              <div className="flex flex-wrap gap-1.5 max-h-32 overflow-y-auto">
                <AnimatePresence mode="popLayout">
                  {brands.map((brand, index) => (
                    <div key={`summary-brand-${index}-${brand}`}>
                      {renderTag(brand, 'brands', index, 'small')}
                    </div>
                  ))}
                </AnimatePresence>
              </div>
            ) : (
              <p className="text-xs text-gray-400 italic">No brands added</p>
            )}
          </div>

          {/* Sites */}
          <div>
            <p className="text-xs font-medium text-gray-600 mb-2">
              Sites ({sites.length})
            </p>
            {sites.length > 0 ? (
              <div className="flex flex-wrap gap-1.5 max-h-32 overflow-y-auto">
                <AnimatePresence mode="popLayout">
                  {sites.map((site, index) => (
                    <div key={`summary-site-${index}-${site}`}>
                      {renderTag(site, 'sites', index, 'small')}
                    </div>
                  ))}
                </AnimatePresence>
              </div>
            ) : (
              <p className="text-xs text-gray-400 italic">No sites added</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
