"use client";

import { useState, useEffect, useCallback } from "react";
import { MapPin, Filter, Loader2, CheckCircle, Building2, MapPin as MapPinIcon, Star, Download } from "lucide-react";
import { apiClient } from "@/lib/api";
import { cn } from "@/lib/utils";
import { SupportedLanguageCode } from "@/components/persona/LanguageSelector";

interface LabData {
  lab_id: string;
  lab_name: string;
  city: string;
  state: string;
  is_codes_covered: string[];
  nabl_accredited: boolean;
  distance_km?: number;
}

export function NablLabLocator({ persona, language }: { persona: "msme" | "consumer" | "student"; language: SupportedLanguageCode }) {
  const [labs, setLabs] = useState<LabData[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState({
    is_codes: "",
    city: "",
    state: "",
    nabl_only: true,
    limit: 20,
  });
  const [sortBy, setSortBy] = useState<"distance" | "name" | "accreditation">("distance");

  const STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh",
    "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra",
    "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha",
    "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar", "Chandigarh", "Dadra and Nagar Haveli",
    "Daman and Diu", "Lakshadweep", "Puducherry", "Jammu and Kashmir", "Ladakh"
  ];

  const handleSearch = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const isCodes = filters.is_codes
        .split(",")
        .map((c) => c.trim().toUpperCase())
        .filter(Boolean);

      const result = await apiClient.findLabs({
        is_codes: isCodes,
        city: filters.city || undefined,
        state: filters.state || undefined,
        nabl_only: filters.nabl_only,
        limit: filters.limit,
      });
      setLabs(result.labs);
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || "Failed to fetch labs");
    } finally {
      setIsLoading(false);
    }
  }, [filters]);

  const handleSort = (field: "distance" | "name" | "accreditation") => {
    setSortBy(field);
  };

  const sortedLabs = [...labs].sort((a, b) => {
    switch (sortBy) {
      case "distance":
        return (a.distance_km || 9999) - (b.distance_km || 9999);
      case "name":
        return a.lab_name.localeCompare(b.lab_name);
      case "accreditation":
        return (b.nabl_accredited === a.nabl_accredited ? 0 : b.nabl_accredited ? 1 : -1);
      default:
        return 0;
    }
  });

  // Load initial data
  useEffect(() => {
    handleSearch();
  }, [handleSearch]);

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Header */}
      <div className="p-4 border-b border-border/50">
        <div className="max-w-7xl mx-auto">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-xl bg-primary/15 flex items-center justify-center">
              <MapPin className="w-6 h-6 text-primary" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-foreground">NABL Lab Locator</h1>
              <p className="text-sm text-muted-foreground">Find BIS-recognized and NABL-accredited testing laboratories</p>
            </div>
          </div>

          {/* Filters */}
          <div className="bg-card border border-border/50 rounded-xl p-4">
            <div className="flex flex-wrap gap-4 items-end">
              <div className="flex-1 min-w-[200px]">
                <label className="block text-xs font-medium text-muted-foreground mb-1">IS Codes (comma-separated)</label>
                <input
                  type="text"
                  value={filters.is_codes}
                  onChange={(e) => setFilters({ ...filters, is_codes: e.target.value })}
                  placeholder="e.g., IS 13252, IS 302"
                  className="w-full px-3 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary text-sm"
                />
              </div>
              <div className="flex-1 min-w-[150px]">
                <label className="block text-xs font-medium text-muted-foreground mb-1">City</label>
                <input
                  type="text"
                  value={filters.city}
                  onChange={(e) => setFilters({ ...filters, city: e.target.value })}
                  placeholder="e.g., Delhi, Mumbai"
                  className="w-full px-3 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary text-sm"
                />
              </div>
              <div className="min-w-[150px]">
                <label className="block text-xs font-medium text-muted-foreground mb-1">State</label>
                <select
                  value={filters.state}
                  onChange={(e) => setFilters({ ...filters, state: e.target.value })}
                  className="w-full px-3 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary text-sm"
                >
                  <option value="">All States</option>
                  {STATES.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div className="flex items-center gap-2">
                <input
                  type="checkbox"
                  id="nabl-only"
                  checked={filters.nabl_only}
                  onChange={(e) => setFilters({ ...filters, nabl_only: e.target.checked })}
                  className="w-4 h-4 text-primary border-border/50 rounded focus:ring-primary"
                />
                <label htmlFor="nabl-only" className="text-sm font-medium cursor-pointer">
                  NABL Accredited Only
                </label>
              </div>
              <div className="flex items-center gap-2">
                <label className="text-xs font-medium text-muted-foreground">Sort by:</label>
                <select
                  value={sortBy}
                  onChange={(e) => handleSort(e.target.value as any)}
                  className="px-3 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary text-sm"
                >
                  <option value="distance">Distance</option>
                  <option value="name">Lab Name</option>
                  <option value="accreditation">Accreditation</option>
                </select>
              </div>
              <button
                onClick={handleSearch}
                disabled={isLoading}
                className="px-6 py-2 bg-primary text-primary-foreground rounded-lg font-medium hover:bg-primary/90 disabled:opacity-50 transition-colors flex items-center gap-2"
              >
                {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Filter className="w-4 h-4" />}
                {isLoading ? "Searching..." : "Search"}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Results */}
      <div className="flex-1 overflow-y-auto p-4">
        <div className="max-w-7xl mx-auto">
          {error && (
            <div className="bg-destructive/10 border border-destructive/30 rounded-xl p-4 mb-6 flex items-center gap-3">
              <MapPinIcon className="w-5 h-5 text-destructive" />
              <span className="text-destructive">{error}</span>
            </div>
          )}

          {!isLoading && labs.length === 0 && !error && (
            <div className="text-center py-12">
              <Building2 className="w-16 h-16 text-muted-foreground/50 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-muted-foreground">No labs found</h3>
              <p className="text-sm text-muted-foreground mt-1">Try adjusting your filters or search criteria</p>
            </div>
          )}

          {labs.length > 0 && (
            <>
              <div className="flex items-center justify-between mb-4">
                <p className="text-sm text-muted-foreground">
                  Found <span className="font-semibold text-foreground">{labs.length}</span> lab{labs.length !== 1 ? "s" : ""}
                  {filters.nabl_only && " (NABL accredited only)"}
                </p>
              </div>

              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {sortedLabs.map((lab) => (
                  <div
                    key={lab.lab_id}
                    className="bg-card border border-border/50 rounded-xl p-5 hover:border-primary/50 transition-colors"
                  >
                    <div className="flex items-start justify-between mb-3">
                      <div className="flex items-center gap-2">
                        <Building2 className="w-5 h-5 text-primary" />
                        <h3 className="font-semibold text-lg truncate">{lab.lab_name}</h3>
                      </div>
                      {lab.nabl_accredited && (
                        <span className="flex items-center gap-1 px-2 py-1 bg-green-500/10 text-green-700 text-xs rounded-full">
                          <CheckCircle className="w-3 h-3" />
                          NABL
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-2 text-sm text-muted-foreground mb-3">
                      <MapPinIcon className="w-4 h-4" />
                      <span>{lab.city}, {lab.state}</span>
                      {lab.distance_km && (
                        <>
                          <span className="w-1 h-1 rounded-full bg-muted-foreground"></span>
                          <span className="flex items-center gap-1 text-primary font-medium">
                            <MapPinIcon className="w-3 h-3" />
                            {lab.distance_km.toFixed(1)} km
                          </span>
                        </>
                      )}
                    </div>

                    {lab.is_codes_covered.length > 0 && (
                      <div className="mb-3">
                        <p className="text-xs font-medium text-muted-foreground mb-2">IS Codes Covered</p>
                        <div className="flex flex-wrap gap-1">
                          {lab.is_codes_covered.slice(0, 5).map((code, i) => (
                            <span
                              key={i}
                              className="px-2 py-1 text-xs bg-muted rounded border border-border/50 font-mono"
                            >
                              {code}
                            </span>
                          ))}
                          {lab.is_codes_covered.length > 5 && (
                            <span className="px-2 py-1 text-xs text-muted-foreground">
                              +{lab.is_codes_covered.length - 5} more
                            </span>
                          )}
                        </div>
                      </div>
                    )}

                    <div className="pt-3 border-t border-border/50 flex items-center justify-between">
                      <span className="text-xs text-muted-foreground font-mono">{lab.lab_id}</span>
                      <button
                        className="px-3 py-1.5 text-xs bg-primary text-primary-foreground rounded hover:bg-primary/90 transition-colors flex items-center gap-1"
                      >
                        <MapPinIcon className="w-3 h-3" />
                        Directions
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}

          {isLoading && (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="w-8 h-8 animate-spin text-primary" />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}