"use client";

import { useState, useEffect, useRef, KeyboardEvent } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X } from 'lucide-react';
import { COUNTRIES } from '@/planner/shared/constants/countries';

interface CountryMultiSelectProps {
  initialCountries?: string[];
  onChange?: (countries: string[]) => void;
  className?: string;
}

export function CountryMultiSelect({
  initialCountries = [],
  onChange,
  className = '',
}: CountryMultiSelectProps) {
  const [countries, setCountries] = useState<string[]>(initialCountries);
  const [input, setInput] = useState('');
  const [showDropdown, setShowDropdown] = useState(false);
  const [filteredCountries, setFilteredCountries] = useState<string[]>([]);
  const [selectedIndex, setSelectedIndex] = useState(-1);
  const [error, setError] = useState<string | null>(null);

  const inputRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    onChange?.(countries);
  }, [countries, onChange]);

  useEffect(() => {
    if (input.trim()) {
      const filtered = COUNTRIES.filter(
        (country) =>
          country.toLowerCase().includes(input.toLowerCase()) &&
          !countries.some((c) => c.toLowerCase() === country.toLowerCase())
      ).slice(0, 10);
      setFilteredCountries(filtered);
      setShowDropdown(filtered.length > 0);
      setSelectedIndex(-1);
    } else {
      setFilteredCountries([]);
      setShowDropdown(false);
      setSelectedIndex(-1);
    }
  }, [input, countries]);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(e.target as Node) &&
        inputRef.current &&
        !inputRef.current.contains(e.target as Node)
      ) {
        setShowDropdown(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const addCountry = (country: string) => {
    const trimmed = country.trim();
    
    if (!trimmed) {
      return;
    }

    if (trimmed.length > 80) {
      setError('Country name must be 80 characters or less');
      return;
    }

    if (countries.some((c) => c.toLowerCase() === trimmed.toLowerCase())) {
      setError('Country already added');
      return;
    }

    setCountries([...countries, trimmed]);
    setInput('');
    setError(null);
    setShowDropdown(false);
    setSelectedIndex(-1);
  };

  const removeCountry = (index: number) => {
    setCountries(countries.filter((_, i) => i !== index));
  };

  const handleInputKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      if (selectedIndex >= 0 && selectedIndex < filteredCountries.length) {
        addCountry(filteredCountries[selectedIndex]);
      } else if (input.trim()) {
        addCountry(input);
      }
    } else if (e.key === ',') {
      e.preventDefault();
      if (input.trim()) {
        addCountry(input);
      }
    } else if (e.key === 'Backspace' && input === '') {
      e.preventDefault();
      if (countries.length > 0) {
        removeCountry(countries.length - 1);
      }
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (filteredCountries.length > 0) {
        setSelectedIndex((prev) =>
          prev < filteredCountries.length - 1 ? prev + 1 : prev
        );
      }
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setSelectedIndex((prev) => (prev > 0 ? prev - 1 : -1));
    } else if (e.key === 'Escape') {
      setShowDropdown(false);
      setSelectedIndex(-1);
    }
  };

  const renderChip = (country: string, index: number) => {
    return (
      <motion.span
        key={`country-${index}`}
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.8 }}
        transition={{ duration: 0.2 }}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full backdrop-blur-sm bg-white/80 border border-gray-200/50 text-gray-700 text-sm"
      >
        <span className="font-medium">{country}</span>
        <button
          type="button"
          onClick={() => removeCountry(index)}
          className="hover:text-error-500 focus:outline-none"
        >
          <X className="w-4 h-4" />
        </button>
      </motion.span>
    );
  };

  return (
    <div className={className}>
      <label className="block text-sm font-medium text-gray-700 mb-2">
        Countries
      </label>
      <div className="space-y-2 relative">
        <div className="flex flex-wrap gap-2 min-h-[42px] p-3 bg-white rounded-lg border border-gray-200">
          <AnimatePresence mode="popLayout">
            {countries.map((country, index) => (
              <div key={`${country}-${index}`}>
                {renderChip(country, index)}
              </div>
            ))}
          </AnimatePresence>
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => {
              setInput(e.target.value);
              setError(null);
            }}
            onKeyDown={handleInputKeyDown}
            onFocus={() => {
              if (input.trim()) {
                setShowDropdown(filteredCountries.length > 0);
              }
            }}
            className="flex-1 min-w-[200px] outline-none text-sm placeholder-gray-400"
            placeholder={
              countries.length === 0
                ? 'Enter country name and press Enter or comma'
                : 'Add another country...'
            }
          />
        </div>

        {showDropdown && filteredCountries.length > 0 && (
          <div
            ref={dropdownRef}
            className="absolute z-10 w-full bg-white border border-gray-200 rounded-lg shadow-lg max-h-60 overflow-y-auto"
          >
            {filteredCountries.map((country, index) => (
              <button
                key={country}
                type="button"
                onClick={() => addCountry(country)}
                className={`w-full text-left px-4 py-2 text-sm hover:bg-primary-50 transition-colors ${
                  index === selectedIndex ? 'bg-primary-100' : ''
                }`}
              >
                {country}
              </button>
            ))}
          </div>
        )}

        {error && <p className="text-xs text-error-500">{error}</p>}
        <p className="text-xs text-gray-500">
          Press Enter or comma to add countries
        </p>
      </div>
    </div>
  );
}
