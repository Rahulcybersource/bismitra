"use client";

import { useState } from "react";
import { Shield, CheckCircle, AlertCircle, FileText, ArrowRight, Search, Download, AlertTriangle } from "lucide-react";
import { apiClient } from "@/lib/api";
import { cn } from "@/lib/utils";
import { SupportedLanguageCode } from "@/components/persona/LanguageSelector";

export function ManasGateway({ persona, language }: { persona: "msme" | "consumer" | "student"; language: SupportedLanguageCode }) {
  const [activeSection, setActiveSection] = useState<"verify" | "fee" | "routes" | "checklist">("verify");

  // Verify License state
  const [verifyCode, setVerifyCode] = useState("");
  const [verifyResult, setVerifyResult] = useState<any>(null);
  const [verifyLoading, setVerifyLoading] = useState(false);

  // Marking Fee state
  const [feeProduct, setFeeProduct] = useState("");
  const [feeHsn, setFeeHsn] = useState("");
  const [feeResult, setFeeResult] = useState<any>(null);
  const [feeLoading, setFeeLoading] = useState(false);

  // Portal Routes state
  const [routesScheme, setRoutesScheme] = useState("");
  const [routesResult, setRoutesResult] = useState<any[]>([]);
  const [routesLoading, setRoutesLoading] = useState(false);

  // MSME Checklist state
  const [checklistScheme, setChecklistScheme] = useState("");
  const [checklistResult, setChecklistResult] = useState<any>(null);
  const [checklistLoading, setChecklistLoading] = useState(false);

  const handleVerify = async () => {
    if (!verifyCode.trim()) return;
    setVerifyLoading(true);
    try {
      const result = await apiClient.verifyLicence({ code: verifyCode.trim() });
      setVerifyResult(result);
    } catch (err: any) {
      setVerifyResult({ error: err.response?.data?.detail || err.message });
    } finally {
      setVerifyLoading(false);
    }
  };

  const handleFee = async () => {
    if (!feeProduct.trim()) return;
    setFeeLoading(true);
    try {
      const result = await apiClient.getMarkingFee(feeProduct.trim(), feeHsn.trim() || undefined);
      setFeeResult(result);
    } catch (err: any) {
      setFeeResult({ error: err.response?.data?.detail || err.message });
    } finally {
      setFeeLoading(false);
    }
  };

  const handleRoutes = async () => {
    setRoutesLoading(true);
    try {
      const result = await apiClient.getPortalRoutes(routesScheme || undefined);
      setRoutesResult(result);
    } catch (err: any) {
      console.error(err);
    } finally {
      setRoutesLoading(false);
    }
  };

  const handleChecklist = async () => {
    setChecklistLoading(true);
    try {
      const result = await apiClient.getMSMEPreAuditChecklist(checklistScheme || undefined);
      setChecklistResult(result);
    } catch (err: any) {
      console.error(err);
    } finally {
      setChecklistLoading(false);
    }
  };

  const sections = [
    { id: "verify", label: "Verify License", icon: Shield, desc: "ISI, CRS, HUID validation" },
    { id: "fee", label: "Marking Fee", icon: FileText, desc: "Fee calculator with MSME concessions" },
    { id: "routes", label: "Portal Routes", icon: ArrowRight, desc: "Step-by-step application pathways" },
    { id: "checklist", label: "MSME Checklist", icon: AlertTriangle, desc: "Pre-audit readiness (6 points)" },
  ];

  return (
    <div className="flex flex-col h-full bg-background">
      {/* Header */}
      <div className="p-4 border-b border-border/50">
        <div className="max-w-6xl mx-auto">
          <div className="flex items-center gap-3 mb-2">
            <div className="w-10 h-10 rounded-xl bg-primary/15 flex items-center justify-center">
              <Shield className="w-6 h-6 text-primary" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-foreground">MANAS Portal Gateway</h1>
              <p className="text-sm text-muted-foreground">BIS License Verification, Marking Fees & Application Pathways</p>
            </div>
          </div>

          {/* Section Tabs */}
          <div className="flex gap-2 overflow-x-auto pb-2">
            {sections.map((section) => (
              <button
                key={section.id}
                onClick={() => setActiveSection(section.id as any)}
                className={cn(
                  "flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors whitespace-nowrap",
                  activeSection === section.id
                    ? "bg-primary text-primary-foreground shadow-tactile"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
              >
                <section.icon className="w-4 h-4" />
                {section.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4">
        <div className="max-w-6xl mx-auto space-y-6">
          {/* Verify License */}
          {activeSection === "verify" && (
            <div className="space-y-6">
              <div className="bg-card border border-border/50 rounded-xl p-6">
                <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
                  <Search className="w-5 h-5" />
                  Verify License / Registration / HUID
                </h2>
                <p className="text-sm text-muted-foreground mb-4">
                  Enter an ISI licence (CM/L-XXXXXXX), CRS registration (R-XXXXXXXX), or Gold HUID (6-char alphanumeric)
                </p>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={verifyCode}
                    onChange={(e) => setVerifyCode(e.target.value.toUpperCase())}
                    placeholder="e.g., CM/L-1234567 or R-12345678 or A1B2C3"
                    className="flex-1 px-4 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary"
                    maxLength={20}
                  />
                  <button
                    onClick={handleVerify}
                    disabled={verifyLoading || !verifyCode.trim()}
                    className="px-6 py-2 bg-primary text-primary-foreground rounded-lg font-medium hover:bg-primary/90 disabled:opacity-50 transition-colors"
                  >
                    {verifyLoading ? "Verifying..." : "Verify"}
                  </button>
                </div>
              </div>

              {verifyResult && (
                <div className="bg-card border border-border/50 rounded-xl p-6">
                  {verifyResult.error ? (
                    <div className="flex items-center gap-3 text-destructive">
                      <AlertCircle className="w-5 h-5" />
                      <span>{verifyResult.error}</span>
                    </div>
                  ) : (
                    <div className="space-y-4">
                      <div className="flex items-center gap-3">
                        <div className={cn(
                          "w-10 h-10 rounded-full flex items-center justify-center",
                          verifyResult.is_valid_format ? "bg-green-500/20" : "bg-destructive/20"
                        )}>
                          {verifyResult.is_valid_format ? (
                            <CheckCircle className="w-6 h-6 text-green-500" />
                          ) : (
                            <AlertCircle className="w-6 h-6 text-destructive" />
                          )}
                        </div>
                        <div>
                          <h3 className="font-semibold text-lg">{verifyResult.code} — {verifyResult.code_type}</h3>
                          <p className="text-sm text-muted-foreground">
                            Format: {verifyResult.is_valid_format ? "Valid ✓" : "Invalid ✗"}
                          </p>
                        </div>
                      </div>

                      {verifyResult.scheme_details && (
                        <div className="border-t pt-4 space-y-2">
                          <h4 className="font-medium">{verifyResult.scheme_details.scheme_name}</h4>
                          <p className="text-sm text-muted-foreground">{verifyResult.scheme_details.description}</p>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-2">
                            <div>
                              <p className="text-xs font-medium text-muted-foreground">Applicable Products</p>
                              <ul className="text-sm space-y-1">
                                {verifyResult.scheme_details.applicable_products.map((p: string, i: number) => (
                                  <li key={i} className="flex items-center gap-1">
                                    <span className="w-1.5 h-1.5 rounded-full bg-primary"></span>
                                    {p}
                                  </li>
                                ))}
                              </ul>
                            </div>
                            <div>
                              <p className="text-xs font-medium text-muted-foreground">Marking Requirements</p>
                              <ul className="text-sm space-y-1">
                                {verifyResult.scheme_details.marking_requirements.map((r: string, i: number) => (
                                  <li key={i} className="flex items-center gap-1">
                                    <span className="w-1.5 h-1.5 rounded-full bg-primary"></span>
                                    {r}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          </div>
                        </div>
                      )}

                      {verifyResult.stop_marking_check && (
                        <div className="bg-amber-500/10 border border-amber-500/30 rounded-lg p-4">
                          <h4 className="font-medium text-amber-700 mb-2 flex items-center gap-2">
                            <AlertTriangle className="w-4 h-4" />
                            Stop-Marking Check Guidance
                          </h4>
                          <p className="text-sm text-amber-800 whitespace-pre-wrap">{verifyResult.stop_marking_check}</p>
                        </div>
                      )}

                      {verifyResult.portal_links && Object.keys(verifyResult.portal_links).length > 0 && (
                        <div className="border-t pt-4">
                          <h4 className="font-medium mb-2">Official Portal Links</h4>
                          <div className="flex flex-wrap gap-2">
                            {Object.entries(verifyResult.portal_links).map(([key, url]) => (
                              <a
                                key={key}
                                href={url as string}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="px-3 py-1.5 bg-muted rounded-lg text-sm hover:bg-muted/80 transition-colors flex items-center gap-1"
                              >
                                <ArrowRight className="w-3 h-3" />
                                {key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
                              </a>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Marking Fee */}
          {activeSection === "fee" && (
            <div className="space-y-6">
              <div className="bg-card border border-border/50 rounded-xl p-6">
                <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
                  <FileText className="w-5 h-5" />
                  Marking Fee Calculator
                </h2>
                <p className="text-sm text-muted-foreground mb-4">
                  Calculate BIS marking fees with MSME concessions (80% Micro/Startup, 50% Small, +10% Women)
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
                  <input
                    type="text"
                    value={feeProduct}
                    onChange={(e) => setFeeProduct(e.target.value)}
                    placeholder="Product description (e.g., USB-C fast charger)"
                    className="px-4 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary"
                  />
                  <input
                    type="text"
                    value={feeHsn}
                    onChange={(e) => setFeeHsn(e.target.value)}
                    placeholder="HSN Code (optional)"
                    className="px-4 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary"
                  />
                </div>
                <button
                  onClick={handleFee}
                  disabled={feeLoading || !feeProduct.trim()}
                  className="px-6 py-2 bg-primary text-primary-foreground rounded-lg font-medium hover:bg-primary/90 disabled:opacity-50 transition-colors"
                >
                  {feeLoading ? "Calculating..." : "Calculate Fee"}
                </button>
              </div>

              {feeResult && (
                <div className="bg-card border border-border/50 rounded-xl p-6 space-y-4">
                  {feeResult.error ? (
                    <div className="flex items-center gap-3 text-destructive">
                      <AlertCircle className="w-5 h-5" />
                      <span>{feeResult.error}</span>
                    </div>
                  ) : (
                    <>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                        <div className="bg-muted/50 rounded-lg p-4">
                          <p className="text-xs text-muted-foreground">Product Category</p>
                          <p className="font-medium">{feeResult.product_category}</p>
                        </div>
                        <div className="bg-muted/50 rounded-lg p-4">
                          <p className="text-xs text-muted-foreground">Scheme</p>
                          <p className="font-medium">{feeResult.scheme}</p>
                        </div>
                        <div className="bg-muted/50 rounded-lg p-4">
                          <p className="text-xs text-muted-foreground">Applicable IS Codes</p>
                          <p className="font-medium">{feeResult.applicable_is_codes.join(", ") || "—"}</p>
                        </div>
                      </div>

                      {feeResult.fee_breakdown.length > 0 && (
                        <div>
                          <h4 className="font-medium mb-3">Fee Breakdown</h4>
                          <div className="overflow-x-auto">
                            <table className="w-full text-sm">
                              <thead>
                                <tr className="text-left text-muted-foreground border-b">
                                  <th className="pb-2">Fee Component</th>
                                  <th className="pb-2 text-right">Amount (₹)</th>
                                  <th className="pb-2">Type</th>
                                </tr>
                              </thead>
                              <tbody>
                                {feeResult.fee_breakdown.map((fee: any, i: number) => (
                                  <tr key={i} className="border-b border-border/50">
                                    <td className="py-2">{fee.fee_name}</td>
                                    <td className="py-2 text-right font-mono">₹{fee.amount_inr.toLocaleString()}</td>
                                    <td className="py-2 text-xs text-muted-foreground">{fee.fee_type || "—"}</td>
                                  </tr>
                                ))}
                                <tr className="font-bold bg-muted/50">
                                  <td className="py-2">Total</td>
                                  <td className="py-2 text-right">₹{feeResult.total_estimated_fees.toLocaleString()}</td>
                                  <td></td>
                                </tr>
                              </tbody>
                            </table>
                          </div>
                        </div>
                      )}

                      {feeResult.msme_concessions.length > 0 && (
                        <div>
                          <h4 className="font-medium mb-3 flex items-center gap-2">
                            <AlertTriangle className="w-4 h-4 text-amber-500" />
                            MSME Concessions Available
                          </h4>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                            {feeResult.msme_concessions.map((conc: any, i: number) => (
                              <div key={i} className="bg-green-500/10 border border-green-500/30 rounded-lg p-3">
                                <p className="font-medium">{conc.category} — {conc.concession_percent}% off</p>
                                <p className="text-sm text-muted-foreground">{conc.description}</p>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {feeResult.notes.length > 0 && (
                        <div className="text-sm text-muted-foreground space-y-1">
                          {feeResult.notes.map((note: string, i: number) => (
                            <p key={i} className="flex items-center gap-2">
                              <span className="w-1.5 h-1.5 rounded-full bg-primary"></span>
                              {note}
                            </p>
                          ))}
                        </div>
                      )}
                    </>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Portal Routes */}
          {activeSection === "routes" && (
            <div className="space-y-6">
              <div className="bg-card border border-border/50 rounded-xl p-6">
                <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
                  <ArrowRight className="w-5 h-5" />
                  Portal Application Pathways
                </h2>
                <p className="text-sm text-muted-foreground mb-4">
                  Step-by-step pathways for Scheme-I (ISI), Scheme-II (CRS), FMCS, and NSWS Jeweller Registration
                </p>
                <div className="flex gap-2 mb-4">
                  <select
                    value={routesScheme}
                    onChange={(e) => setRoutesScheme(e.target.value)}
                    className="px-4 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary"
                  >
                    <option value="">All Schemes</option>
                    <option value="SCHEME_I">Scheme-I (ISI Mark)</option>
                    <option value="SCHEME_II">Scheme-II (CRS)</option>
                    <option value="FMCS">FMCS (Foreign Manufacturers)</option>
                    <option value="HALLMARKING">Hallmarking / NSWS Jeweller</option>
                  </select>
                  <button
                    onClick={handleRoutes}
                    disabled={routesLoading}
                    className="px-6 py-2 bg-primary text-primary-foreground rounded-lg font-medium hover:bg-primary/90 disabled:opacity-50 transition-colors"
                  >
                    {routesLoading ? "Loading..." : "Load Routes"}
                  </button>
                </div>
              </div>

              {routesResult.length > 0 && (
                <div className="space-y-6">
                  {routesResult.map((route: any) => (
                    <div key={route.scheme} className="bg-card border border-border/50 rounded-xl p-6 space-y-4">
                      <div className="flex items-start justify-between">
                        <div>
                          <h3 className="text-xl font-bold">{route.scheme_display}</h3>
                          <p className="text-sm text-muted-foreground">Estimated: {route.total_estimated_days} days total</p>
                        </div>
                        <div className="flex gap-2">
                          {Object.entries(route.key_portal_urls).map(([key, url]) => (
                            <a
                              key={key}
                              href={url as string}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="px-3 py-1.5 bg-muted rounded-lg text-sm hover:bg-muted/80 transition-colors flex items-center gap-1"
                            >
                              <ArrowRight className="w-3 h-3" />
                              {key}
                            </a>
                          ))}
                        </div>
                      </div>

                      <div className="space-y-3">
                        {route.steps.map((step: any) => (
                          <div key={step.step} className="flex gap-4 p-4 bg-muted/50 rounded-lg">
                            <div className="w-8 h-8 rounded-full bg-primary text-primary-foreground flex items-center justify-center font-bold flex-shrink-0">
                              {step.step}
                            </div>
                            <div className="flex-1">
                              <h4 className="font-medium">{step.title}</h4>
                              <p className="text-sm text-muted-foreground mt-1">{step.description}</p>
                              {step.documents_required.length > 0 && (
                                <div className="mt-2">
                                  <p className="text-xs font-medium text-muted-foreground mb-1">Documents Required:</p>
                                  <ul className="text-xs text-muted-foreground space-y-1">
                                    {step.documents_required.map((doc: string, i: number) => (
                                      <li key={i} className="flex items-center gap-1">
                                        <span className="w-1 h-1 rounded-full bg-primary"></span>
                                        {doc}
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                              {step.estimated_days && (
                                <p className="text-xs text-amber-600 mt-1">Estimated: {step.estimated_days} days</p>
                              )}
                              {step.action_url && (
                                <a
                                  href={step.action_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-sm text-primary hover:underline mt-2 inline-flex items-center gap-1"
                                >
                                  <ArrowRight className="w-3 h-3" />
                                  Action Link
                                </a>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* MSME Pre-Audit Checklist */}
          {activeSection === "checklist" && (
            <div className="space-y-6">
              <div className="bg-card border border-border/50 rounded-xl p-6">
                <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
                  <AlertTriangle className="w-5 h-5" />
                  MSME Pre-Audit Readiness Checklist
                </h2>
                <p className="text-sm text-muted-foreground mb-4">
                  6-point factory audit readiness checklist for Scheme-I, Scheme-II, and FMCS
                </p>
                <div className="flex gap-2 mb-4">
                  <select
                    value={checklistScheme}
                    onChange={(e) => setChecklistScheme(e.target.value)}
                    className="px-4 py-2 border border-border/50 rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary"
                  >
                    <option value="">All Schemes</option>
                    <option value="SCHEME_I">Scheme-I (ISI Mark)</option>
                    <option value="SCHEME_II">Scheme-II (CRS)</option>
                    <option value="FMCS">FMCS (Foreign Manufacturers)</option>
                  </select>
                  <button
                    onClick={handleChecklist}
                    disabled={checklistLoading}
                    className="px-6 py-2 bg-primary text-primary-foreground rounded-lg font-medium hover:bg-primary/90 disabled:opacity-50 transition-colors"
                  >
                    {checklistLoading ? "Loading..." : "Load Checklist"}
                  </button>
                </div>
              </div>

              {checklistResult && (
                <div className="bg-card border border-border/50 rounded-xl p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold">Total Items: {checklistResult.total_items}</h3>
                    <span className="text-sm text-muted-foreground">Categories: {checklistResult.categories.join(", ")}</span>
                  </div>
                  <div className="space-y-3">
                    {checklistResult.checklist.map((item: any, i: number) => (
                      <div
                        key={item.id}
                        className="p-4 bg-muted/50 rounded-lg border border-border/50"
                      >
                        <div className="flex items-start gap-3">
                          <div className="w-8 h-8 rounded-full bg-primary/10 text-primary flex items-center justify-center font-medium flex-shrink-0">
                            {i + 1}
                          </div>
                          <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                              <h4 className="font-medium">{item.item}</h4>
                              {item.required && (
                                <span className="px-2 py-0.5 text-xs bg-red-500/10 text-red-600 rounded">Required</span>
                              )}
                            </div>
                            <p className="text-sm text-muted-foreground">{item.description}</p>
                            {item.reference && (
                              <p className="text-xs text-muted-foreground mt-1">Ref: {item.reference}</p>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}