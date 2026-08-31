"use client";

import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Edit2, Trash2 } from 'lucide-react';
import { Button } from '@/planner/shared/components/ui/Button';

interface RoleBuilderProps {
  initialScopes?: {
    brands: string[];
    countries: string[];
    sites: string[];
    departments: string[];
    industries: string[];
    businessDomains: string[];
  };
  existingRoles?: Role[];
  requireSelection?: boolean;
  onRoleSave?: (role: Role) => void | Promise<void>;
  onRoleDelete?: (roleId: string) => void | Promise<void>;
  className?: string;
}

interface Role {
  id?: string;
  name: string;
  brands: string[];
  countries: string[];
  sites: string[];
  departments: string[];
  industries: string[];
  businessDomains: string[];
}

const loadFromLocalStorage = (key: string): string[] => {
  try {
    if (typeof window === 'undefined') return [];
    const data = localStorage.getItem(key);
    return data ? JSON.parse(data) : [];
  } catch {
    return [];
  }
};

const getScopesFromProps = (props: RoleBuilderProps) => {
  if (props.initialScopes) {
    return props.initialScopes;
  }

  return {
    brands: loadFromLocalStorage('scope.brands'),
    countries: loadFromLocalStorage('scope.countries'),
    sites: loadFromLocalStorage('scope.sites'),
    departments: loadFromLocalStorage('scope.departments'),
    industries: loadFromLocalStorage('scope.industries'),
    businessDomains: loadFromLocalStorage('scope.businessDomains'),
  };
};

export function RoleBuilder({
  initialScopes,
  existingRoles = [],
  requireSelection = true,
  onRoleSave,
  onRoleDelete,
  className = '',
}: RoleBuilderProps) {
  const scopes = getScopesFromProps({ initialScopes });
  
  const [roleName, setRoleName] = useState('');
  const [selectedBrands, setSelectedBrands] = useState<string[]>([]);
  const [selectedCountries, setSelectedCountries] = useState<string[]>([]);
  const [selectedDepartments, setSelectedDepartments] = useState<string[]>([]);
  const [selectedSites, setSelectedSites] = useState<string[]>([]);
  const [selectedIndustries, setSelectedIndustries] = useState<string[]>([]);
  const [selectedBusinessDomains, setSelectedBusinessDomains] = useState<string[]>([]);
  const [editingRoleId, setEditingRoleId] = useState<string | null>(null);
  const [roleNameError, setRoleNameError] = useState<string | null>(null);
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const [deleteConfirmId, setDeleteConfirmId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  const hasNoScopes = 
    scopes.brands.length === 0 &&
    scopes.countries.length === 0 &&
    scopes.sites.length === 0 &&
    scopes.departments.length === 0 &&
    scopes.industries.length === 0 &&
    scopes.businessDomains.length === 0;

  const hasAnySelection = 
    selectedBrands.length > 0 ||
    selectedCountries.length > 0 ||
    selectedDepartments.length > 0 ||
    selectedSites.length > 0 ||
    selectedIndustries.length > 0 ||
    selectedBusinessDomains.length > 0;

  const toggleSelection = (category: 'brands' | 'countries' | 'departments' | 'sites' | 'industries' | 'businessDomains', value: string) => {
    const setters = {
      brands: setSelectedBrands,
      countries: setSelectedCountries,
      departments: setSelectedDepartments,
      sites: setSelectedSites,
      industries: setSelectedIndustries,
      businessDomains: setSelectedBusinessDomains,
    };

    const getters = {
      brands: selectedBrands,
      countries: selectedCountries,
      departments: selectedDepartments,
      sites: selectedSites,
      industries: selectedIndustries,
      businessDomains: selectedBusinessDomains,
    };

    const current = getters[category];
    const setter = setters[category];

    if (current.includes(value)) {
      setter(current.filter(v => v !== value));
    } else {
      setter([...current, value]);
    }

    if (selectionError) {
      setSelectionError(null);
    }
  };

  const removeFromSelection = (category: 'brands' | 'countries' | 'departments' | 'sites' | 'industries' | 'businessDomains', value: string) => {
    toggleSelection(category, value);
  };

  const validateRole = (): boolean => {
    let isValid = true;

    if (!roleName.trim()) {
      setRoleNameError('Role name is required');
      isValid = false;
    } else {
      setRoleNameError(null);
    }

    if (requireSelection && !hasAnySelection) {
      setSelectionError('Select at least one scope (brand, country, department, or site)');
      isValid = false;
    } else {
      setSelectionError(null);
    }

    return isValid;
  };

  const resetForm = () => {
    setRoleName('');
    setSelectedBrands([]);
    setSelectedCountries([]);
    setSelectedDepartments([]);
    setSelectedSites([]);
    setSelectedIndustries([]);
    setSelectedBusinessDomains([]);
    setEditingRoleId(null);
    setRoleNameError(null);
    setSelectionError(null);
  };

  const loadRoleForEditing = (role: Role) => {
    setRoleName(role.name);
    setSelectedBrands(role.brands || []);
    setSelectedCountries(role.countries || []);
    setSelectedDepartments(role.departments || []);
    setSelectedSites(role.sites || []);
    setSelectedIndustries(role.industries || []);
    setSelectedBusinessDomains(role.businessDomains || []);
    setEditingRoleId(role.id || null);
    setRoleNameError(null);
    setSelectionError(null);

    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleSave = async () => {
    if (!validateRole()) {
      return;
    }

    setIsSaving(true);

    const role: Role = {
      id: editingRoleId || undefined,
      name: roleName.trim(),
      brands: selectedBrands,
      countries: selectedCountries,
      departments: selectedDepartments,
      sites: selectedSites,
      industries: selectedIndustries,
      businessDomains: selectedBusinessDomains,
    };

    try {
      await onRoleSave?.(role);
      resetForm();
    } catch (error) {
      console.error('Error saving role:', error);
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async (roleId: string) => {
    try {
      await onRoleDelete?.(roleId);
      setDeleteConfirmId(null);
      
      if (editingRoleId === roleId) {
        resetForm();
      }
    } catch (error) {
      console.error('Error deleting role:', error);
    }
  };

  const isScopeAvailable = (value: string, category: keyof typeof scopes): boolean => {
    return scopes[category].includes(value);
  };

  const renderTile = (value: string, category: 'brands' | 'countries' | 'departments' | 'sites' | 'industries' | 'businessDomains') => {
    const getters = {
      brands: selectedBrands,
      countries: selectedCountries,
      departments: selectedDepartments,
      sites: selectedSites,
      industries: selectedIndustries,
      businessDomains: selectedBusinessDomains,
    };

    const isSelected = getters[category].includes(value);
    const isAvailable = isScopeAvailable(value, category);

    return (
      <motion.button
        key={value}
        type="button"
        onClick={() => isAvailable && toggleSelection(category, value)}
        disabled={!isAvailable}
        className={`px-4 py-2 text-sm font-medium rounded-md transition-all ${
          isSelected
            ? 'bg-primary-500 border-primary-500 text-white hover:bg-primary-700'
            : isAvailable
            ? 'bg-white border border-gray-200 text-gray-700 hover:border-primary-300 hover:bg-primary-50'
            : 'bg-gray-100 border border-gray-200 text-gray-400 opacity-50 cursor-not-allowed'
        }`}
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.2 }}
      >
        {value}
      </motion.button>
    );
  };

  const renderScopeGroup = (
    title: string,
    category: 'brands' | 'countries' | 'departments' | 'sites' | 'industries' | 'businessDomains',
    values: string[]
  ) => {
    if (values.length === 0) {
      return (
        <div key={category}>
          <p className="text-sm font-medium text-gray-700 mb-2">{title}</p>
          <p className="text-xs text-gray-400 italic">No {title.toLowerCase()} available</p>
        </div>
      );
    }

    return (
      <div key={category}>
        <p className="text-sm font-medium text-gray-700 mb-2">{title}</p>
        <div className="flex flex-wrap gap-2">
          {values.map(value => renderTile(value, category))}
        </div>
      </div>
    );
  };

  const renderChip = (value: string, category: 'brands' | 'countries' | 'departments' | 'sites' | 'industries' | 'businessDomains', isAvailable: boolean) => {
    return (
      <motion.span
        key={`${category}-${value}`}
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.8 }}
        transition={{ duration: 0.15 }}
        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium ${
          isAvailable
            ? 'bg-primary-100 text-primary-800 border border-primary-200'
            : 'bg-gray-100 text-gray-500 border border-gray-300 opacity-60'
        }`}
        title={!isAvailable ? 'This scope was removed — update in Scopes step' : ''}
      >
        <span>{value}</span>
        <button
          type="button"
          onClick={() => removeFromSelection(category, value)}
          className="hover:text-error-500 focus:outline-none"
          disabled={!isAvailable}
        >
          <X className="w-3 h-3" />
        </button>
      </motion.span>
    );
  };

  if (hasNoScopes) {
    return (
      <div className={`p-8 text-center ${className}`}>
        <p className="text-gray-600">
          No scopes available — go to Scopes step to add Brands, Sites, Countries, and Departments.
        </p>
      </div>
    );
  }

  return (
    <div className={`${className}`}>
      <div className="grid lg:grid-cols-10 grid-cols-1 gap-6">
        {/* Left Column - Role Builder (70%) */}
        <div className="lg:col-span-7 space-y-6">
          {/* Role Name Input */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2" htmlFor="role-name">
              Role Name {editingRoleId && <span className="text-xs text-primary-600">(Editing)</span>}
            </label>
            <input
              id="role-name"
              type="text"
              value={roleName}
              onChange={(e) => {
                setRoleName(e.target.value);
                if (roleNameError) setRoleNameError(null);
              }}
              className={`w-full rounded-md border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500 ${
                roleNameError ? 'border-error-500' : 'border-gray-200'
              }`}
              placeholder="e.g., Dove India HR"
            />
            {roleNameError && (
              <p className="mt-1 text-xs text-error-500">{roleNameError}</p>
            )}
          </div>

          {/* Scope Selection Groups */}
          <div className="space-y-4">
            {renderScopeGroup('Industries', 'industries', scopes.industries)}
            {renderScopeGroup('Business Domains', 'businessDomains', scopes.businessDomains)}
            {renderScopeGroup('Brands', 'brands', scopes.brands)}
            {renderScopeGroup('Countries / Regions', 'countries', scopes.countries)}
            {renderScopeGroup('Departments', 'departments', scopes.departments)}
            {renderScopeGroup('Sites', 'sites', scopes.sites)}
          </div>

          {selectionError && (
            <p className="text-xs text-error-500">{selectionError}</p>
          )}

          {/* Action Buttons */}
          <div className="flex items-center gap-3 pt-4">
            <Button
              type="button"
              variant="primary"
              onClick={handleSave}
              disabled={isSaving}
            >
              {isSaving ? 'Saving...' : editingRoleId ? 'Update Role' : 'Save Role'}
            </Button>
            {editingRoleId && (
              <Button
                type="button"
                variant="outline"
                onClick={resetForm}
              >
                Cancel
              </Button>
            )}
          </div>
        </div>

        {/* Right Column - Summary & Existing Roles (30%) */}
        <div className="lg:col-span-3 space-y-4">
          {/* Live Role Summary */}
          <div className="bg-white rounded-xl border border-gray-200 shadow-md p-4 lg:sticky lg:top-4">
            <h3 className="text-sm font-semibold text-gray-950 mb-3">Current Role</h3>
            
            <div className="mb-3">
              <p className="text-xs font-medium text-gray-600 mb-1">Name</p>
              <p className="text-sm text-gray-900">{roleName || 'Untitled Role'}</p>
            </div>

            {hasAnySelection ? (
              <div className="space-y-3">
                {selectedIndustries.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-gray-600 mb-1">Industries</p>
                    <div className="flex flex-wrap gap-1.5">
                      <AnimatePresence mode="popLayout">
                        {selectedIndustries.map(item => 
                          renderChip(item, 'industries', isScopeAvailable(item, 'industries'))
                        )}
                      </AnimatePresence>
                    </div>
                  </div>
                )}

                {selectedBusinessDomains.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-gray-600 mb-1">Business Domains</p>
                    <div className="flex flex-wrap gap-1.5">
                      <AnimatePresence mode="popLayout">
                        {selectedBusinessDomains.map(domain => 
                          renderChip(domain, 'businessDomains', isScopeAvailable(domain, 'businessDomains'))
                        )}
                      </AnimatePresence>
                    </div>
                  </div>
                )}

                {selectedBrands.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-gray-600 mb-1">Brands</p>
                    <div className="flex flex-wrap gap-1.5">
                      <AnimatePresence mode="popLayout">
                        {selectedBrands.map(brand => 
                          renderChip(brand, 'brands', isScopeAvailable(brand, 'brands'))
                        )}
                      </AnimatePresence>
                    </div>
                  </div>
                )}

                {selectedCountries.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-gray-600 mb-1">Countries</p>
                    <div className="flex flex-wrap gap-1.5">
                      <AnimatePresence mode="popLayout">
                        {selectedCountries.map(country => 
                          renderChip(country, 'countries', isScopeAvailable(country, 'countries'))
                        )}
                      </AnimatePresence>
                    </div>
                  </div>
                )}

                {selectedDepartments.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-gray-600 mb-1">Departments</p>
                    <div className="flex flex-wrap gap-1.5">
                      <AnimatePresence mode="popLayout">
                        {selectedDepartments.map(dept => 
                          renderChip(dept, 'departments', isScopeAvailable(dept, 'departments'))
                        )}
                      </AnimatePresence>
                    </div>
                  </div>
                )}

                {selectedSites.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-gray-600 mb-1">Sites</p>
                    <div className="flex flex-wrap gap-1.5">
                      <AnimatePresence mode="popLayout">
                        {selectedSites.map(site => 
                          renderChip(site, 'sites', isScopeAvailable(site, 'sites'))
                        )}
                      </AnimatePresence>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-gray-400 italic">No scopes selected</p>
            )}
          </div>

          {/* Existing Roles List */}
          {existingRoles.length > 0 && (
            <div className="bg-white rounded-xl border border-gray-200 shadow-md p-4">
              <h3 className="text-sm font-semibold text-gray-950 mb-3">Created Roles</h3>
              <div className="space-y-3 max-h-96 overflow-y-auto">
                {existingRoles.map(role => (
                  <div
                    key={role.id}
                    className="bg-gray-50 rounded-lg border border-gray-200 p-3"
                  >
                    <div className="flex items-start justify-between mb-2">
                      <p className="text-sm font-semibold text-gray-900">{role.name}</p>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => loadRoleForEditing(role)}
                          className="p-1 text-gray-600 hover:text-primary-600 transition-colors"
                          title="Edit role"
                        >
                          <Edit2 className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setDeleteConfirmId(role.id || null)}
                          className="p-1 text-gray-600 hover:text-error-600 transition-colors"
                          title="Delete role"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>

                    {/* Role Scopes */}
                    <div className="space-y-2">
                      {role.industries && role.industries.length > 0 && (
                        <div>
                          <p className="text-xs text-gray-500 mb-1">Industries</p>
                          <div className="flex flex-wrap gap-1">
                            {role.industries.map(item => (
                              <span
                                key={item}
                                className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                                  isScopeAvailable(item, 'industries')
                                    ? 'bg-primary-100 text-primary-800'
                                    : 'bg-gray-100 text-gray-500 opacity-60'
                                }`}
                                title={!isScopeAvailable(item, 'industries') ? 'This scope was removed' : ''}
                              >
                                {item}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {role.businessDomains && role.businessDomains.length > 0 && (
                        <div>
                          <p className="text-xs text-gray-500 mb-1">Business Domains</p>
                          <div className="flex flex-wrap gap-1">
                            {role.businessDomains.map(domain => (
                              <span
                                key={domain}
                                className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                                  isScopeAvailable(domain, 'businessDomains')
                                    ? 'bg-primary-100 text-primary-800'
                                    : 'bg-gray-100 text-gray-500 opacity-60'
                                }`}
                                title={!isScopeAvailable(domain, 'businessDomains') ? 'This scope was removed' : ''}
                              >
                                {domain}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {role.brands && role.brands.length > 0 && (
                        <div>
                          <p className="text-xs text-gray-500 mb-1">Brands</p>
                          <div className="flex flex-wrap gap-1">
                            {role.brands.map(brand => (
                              <span
                                key={brand}
                                className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                                  isScopeAvailable(brand, 'brands')
                                    ? 'bg-primary-100 text-primary-800'
                                    : 'bg-gray-100 text-gray-500 opacity-60'
                                }`}
                                title={!isScopeAvailable(brand, 'brands') ? 'This scope was removed' : ''}
                              >
                                {brand}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {role.countries && role.countries.length > 0 && (
                        <div>
                          <p className="text-xs text-gray-500 mb-1">Countries</p>
                          <div className="flex flex-wrap gap-1">
                            {role.countries.map(country => (
                              <span
                                key={country}
                                className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                                  isScopeAvailable(country, 'countries')
                                    ? 'bg-primary-100 text-primary-800'
                                    : 'bg-gray-100 text-gray-500 opacity-60'
                                }`}
                                title={!isScopeAvailable(country, 'countries') ? 'This scope was removed' : ''}
                              >
                                {country}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {role.departments && role.departments.length > 0 && (
                        <div>
                          <p className="text-xs text-gray-500 mb-1">Departments</p>
                          <div className="flex flex-wrap gap-1">
                            {role.departments.map(dept => (
                              <span
                                key={dept}
                                className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                                  isScopeAvailable(dept, 'departments')
                                    ? 'bg-primary-100 text-primary-800'
                                    : 'bg-gray-100 text-gray-500 opacity-60'
                                }`}
                                title={!isScopeAvailable(dept, 'departments') ? 'This scope was removed' : ''}
                              >
                                {dept}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {role.sites && role.sites.length > 0 && (
                        <div>
                          <p className="text-xs text-gray-500 mb-1">Sites</p>
                          <div className="flex flex-wrap gap-1">
                            {role.sites.map(site => (
                              <span
                                key={site}
                                className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                                  isScopeAvailable(site, 'sites')
                                    ? 'bg-primary-100 text-primary-800'
                                    : 'bg-gray-100 text-gray-500 opacity-60'
                                }`}
                                title={!isScopeAvailable(site, 'sites') ? 'This scope was removed' : ''}
                              >
                                {site}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Delete Confirmation Modal */}
      {deleteConfirmId && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="bg-white rounded-xl shadow-xl p-6 max-w-md w-full"
          >
            <h3 className="text-lg font-semibold text-gray-900 mb-2">Delete Role</h3>
            <p className="text-sm text-gray-600 mb-6">
              Are you sure you want to delete this role? This action cannot be undone.
            </p>
            <div className="flex items-center justify-end gap-3">
              <Button
                type="button"
                variant="outline"
                onClick={() => setDeleteConfirmId(null)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="danger"
                onClick={() => handleDelete(deleteConfirmId)}
              >
                Delete
              </Button>
            </div>
          </motion.div>
        </div>
      )}
    </div>
  );
}
