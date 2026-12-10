"use client";

import { useState } from "react";
import { Search, Download, Loader2, AlertCircle, CheckCircle, FileText, Factory, Shield, MapPin, Clock, IndianRupee } from "lucide-react";
import { apiClient, ComplianceRequest, ComplianceResponse } from "@/lib/api";
import { cn, formatDate } from "@/lib/utils";
import { jsPDF } from "jspdf";
import "jspdf-autotable";
import { SupportedLanguageCode } from "@/components/persona/LanguageSelector";

interface ComplianceCheckerProps {
  persona: "msme" | "consumer" | "student";
  language: SupportedLanguageCode;
}

export function ComplianceChecker({ persona, language }: ComplianceCheckerProps) {
  const [productDescription, setProductDescription] = useState("");
  const [result, setResult] = useState<ComplianceResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!productDescription.trim() || isLoading) return;

    setIsLoading(true);
    setError(null);
    setResult(null);

    try {
      const request: ComplianceRequest = {
        product_description: productDescription.trim(),
        persona,
        language,
      };

      const response = await apiClient.complianceCheck(request);
      setResult(response);
    } catch (err) {
      setError("Failed to generate compliance report. Please try again.");
      console.error("Compliance check error:", err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDownload = () => {
    if (!result) return;

    const doc = new jsPDF();
    const pageWidth = doc.internal.pageSize.getWidth();
    let y = 20;

    // Header
    doc.setFontSize(20);
    doc.setTextColor(14, 116, 144); // Primary color
    doc.text("BIS Mitra - Product Compliance Report", pageWidth / 2, y, { align: "center" });
    y += 10;

    doc.setFontSize(10);
    doc.setTextColor(100);
    doc.text(`Generated: ${formatDate(new Date())} | Persona: ${persona} | Language: ${language}`, pageWidth / 2, y, { align: "center" });
    y += 15;

    // Product Summary
    doc.setFontSize(14);
    doc.setTextColor(0);
    doc.text("Product Description", 14, y);
    y += 7;
    doc.setFontSize(10);
    doc.setTextColor(50);
    const summaryLines = doc.splitTextToSize(result.product_summary, pageWidth - 28);
    doc.text(summaryLines, 14, y);
    y += summaryLines.length * 5 + 10;

    // Applicable Standards Table
    if (result.applicable_standards.length > 0) {
      doc.setFontSize(14);
      doc.setTextColor(0);
      doc.text("Applicable Standards", 14, y);
      y += 7;

      const tableData = result.applicable_standards.map((s, i) => [
        i + 1,
        s.is_code,
        s.title,
        s.scheme,
        s.mandatory ? "Yes" : "No",
        s.clause_summary,
      ]);

      (doc as any).autoTable({
        startY: y,
        head: [["#", "IS Code", "Title", "Scheme", "Mandatory", "Key Clauses"]],
        body: tableData,
        theme: "striped",
        headStyles: { fillColor: [14, 116, 144] },
        styles: { fontSize: 8, cellPadding: 3 },
        columnStyles: { 2: { cellWidth: 60 }, 5: { cellWidth: 20 } },
      });
      y = (doc as any).lastAutoTable.finalY + 10;
    }

    // Certification Scheme
    doc.setFontSize(14);
    doc.setTextColor(0);
    doc.text("Certification Scheme", 14, y);
    y += 7;
    doc.setFontSize(10);
    doc.setTextColor(50);
    doc.text(result.certification_scheme, 14, y);
    y += 10;

    // Mandatory Status
    doc.setFontSize(14);
    doc.setTextColor(0);
    doc.text("Mandatory Certification", 14, y);
    y += 7;
    doc.setFontSize(10);
    const color = result.mandatory_status ? [22, 163, 74] : [239, 68, 68];
    doc.setTextColor(color[0], color[1], color[2]);
    doc.text(result.mandatory_status ? "YES - Mandatory under QCO" : "NO - Voluntary", 14, y);
    y += 15;

    // Fee Estimates
    if (result.estimated_fees.length > 0) {
      doc.setFontSize(14);
      doc.setTextColor(0);
      doc.text("Estimated Fees (INR)", 14, y);
      y += 7;

      const feeData = result.estimated_fees.map((f) => [
        f.fee_name,
        `₹${f.amount_inr.toLocaleString()}`,
        f.description,
      ]);

      (doc as any).autoTable({
        startY: y,
        head: [["Fee", "Amount", "Description"]],
        body: feeData,
        theme: "striped",
        headStyles: { fillColor: [14, 116, 144] },
        styles: { fontSize: 9, cellPadding: 3 },
      });
      y = (doc as any).lastAutoTable.finalY + 10;
    }

    // Testing Labs
    if (result.testing_labs.length > 0) {
      doc.setFontSize(14);
      doc.setTextColor(0);
      doc.text("Nearby BIS-Recognized Testing Labs", 14, y);
      y += 7;

      const labData = result.testing_labs.slice(0, 10).map((l) => [
        l.lab_name,
        `${l.city}, ${l.state}`,
        l.is_codes_covered.join(", "),
        l.nabl_accredited ? "Yes" : "No",
      ]);

      (doc as any).autoTable({
        startY: y,
        head: [["Lab Name", "Location", "IS Codes Covered", "NABL"]],
        body: labData,
        theme: "striped",
        headStyles: { fillColor: [14, 116, 144] },
        styles: { fontSize: 8, cellPadding: 3 },
      });
      y = (doc as any).lastAutoTable.finalY + 10;
    }

    // Timeline
    doc.setFontSize(14);
    doc.setTextColor(0);
    doc.text("Estimated Timeline", 14, y);
    y += 7;
    doc.setFontSize(10);
    doc.setTextColor(50);
    doc.text(`Approximately ${result.timeline_days} days for complete certification`, 14, y);
    y += 10;

    // Next Steps
    if (result.next_steps.length > 0) {
      doc.setFontSize(14);
      doc.setTextColor(0);
      doc.text("Recommended Next Steps", 14, y);
      y += 7;
      doc.setFontSize(10);
      doc.setTextColor(50);
      result.next_steps.forEach((step, i) => {
        const lines = doc.splitTextToSize(`${i + 1}. ${step}`, pageWidth - 28);
        doc.text(lines, 14, y);
        y += lines.length * 5 + 3;
      });
    }

    // Footer
    y += 10;
    doc.setFontSize(8);
    doc.setTextColor(150);
    doc.text("Disclaimer: This is an AI-generated summary. Verify all information with official BIS sources.", pageWidth / 2, y, { align: "center" });
    y += 5;
    doc.text("Official Portal: https://www.bis.gov.in | ManakOnline: https://manakonline.bis.gov.in", pageWidth / 2, y, { align: "center" });

    doc.save(`BIS_Compliance_${productDescription.slice(0, 30).replace(/[^a-zA-Z0-9]/g, '_')}.pdf`);
  };

  return (
    <div className="flex flex-col h-full max-w-4xl mx-auto p-6 space-y-6 overflow-y-auto">
      {/* Header */}
      <div className="text-center">
        <h1 className="text-3xl font-bold flex items-center justify-center gap-2">
          <FileText className="w-8 h-8 text-primary" />
          Product Compliance Checker
        </h1>
        <p className="text-muted-foreground mt-2">
          Enter a product description to get applicable IS codes, certification scheme, fees, and testing labs
        </p>
      </div>

      {/* Input Form */}
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium mb-2">Product Description</label>
          <textarea
            value={productDescription}
            onChange={(e) => setProductDescription(e.target.value)}
            placeholder="e.g., Smart ceiling fan with remote control and IoT connectivity, 1200mm sweep, BLDC motor"
            className="w-full min-h-[100px] p-3 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary resize-y"
            rows={4}
            required
          />
          <p className="text-xs text-muted-foreground mt-1">
            Describe the product in plain language (type, features, usage, target market)
          </p>
        </div>

        <button
          type="submit"
          disabled={!productDescription.trim() || isLoading}
          className={cn(
            "w-full py-3 px-6 rounded-lg bg-primary text-primary-foreground font-medium transition-colors disabled:opacity-50",
            isLoading ? "bg-muted" : "hover:bg-primary/90"
          )}
        >
          {isLoading ? (
            <span className="flex items-center justify-center gap-2">
              <Loader2 className="w-5 h-5 animate-spin" />
              Analyzing...
            </span>
          ) : (
            <span className="flex items-center justify-center gap-2">
              <Search className="w-5 h-5" />
              Generate Compliance Report
            </span>
          )}
        </button>
      </form>

      {/* Error */}
      {error && (
        <div className="border border-destructive bg-destructive/10 text-destructive p-4 rounded-lg flex items-start gap-3">
          <AlertCircle className="w-5 h-5 mt-0.5" />
          <p>{error}</p>
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="space-y-6 animate-fade-in">
          {/* Product Summary */}
          <div className="bg-card border rounded-xl p-5">
            <h2 className="text-lg font-semibold flex items-center gap-2 mb-3">
              <FileText className="w-5 h-5 text-primary" />
              Product Summary
            </h2>
            <p className="text-muted-foreground">{result.product_summary}</p>
          </div>

          {/* Certification Scheme & Mandatory Status */}
          <div className="grid md:grid-cols-2 gap-4">
            <div className="bg-card border rounded-xl p-5">
              <h2 className="text-lg font-semibold flex items-center gap-2 mb-3">
                <Shield className="w-5 h-5 text-primary" />
                Certification Scheme
              </h2>
              <p className="text-muted-foreground">{result.certification_scheme}</p>
            </div>

            <div className="bg-card border rounded-xl p-5">
              <h2 className="text-lg font-semibold flex items-center gap-2 mb-3">
                {result.mandatory_status ? (
                  <CheckCircle className="w-5 h-5 text-success-500" />
                ) : (
                  <AlertCircle className="w-5 h-5 text-warning-500" />
                )}
                Mandatory Status
              </h2>
              <p className={cn("font-medium", result.mandatory_status ? "text-success-600" : "text-warning-600")}>
                {result.mandatory_status ? "Mandatory under QCO" : "Voluntary"}
              </p>
            </div>
          </div>

          {/* Applicable Standards */}
          {result.applicable_standards.length > 0 && (
            <div className="bg-card border rounded-xl p-5">
              <h2 className="text-lg font-semibold flex items-center gap-2 mb-4">
                <Factory className="w-5 h-5 text-primary" />
                Applicable Indian Standards ({result.applicable_standards.length})
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="pb-2 pr-4">IS Code</th>
                      <th className="pb-2 pr-4">Title</th>
                      <th className="pb-2 pr-4">Scheme</th>
                      <th className="pb-2 pr-4">Mandatory</th>
                      <th className="pb-2">Key Clauses</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.applicable_standards.map((std, i) => (
                      <tr key={i} className="border-b last:border-0">
                        <td className="py-2 pr-4 font-mono font-medium">{std.is_code}</td>
                        <td className="py-2 pr-4">{std.title}</td>
                        <td className="py-2 pr-4">
                          <span className="px-2 py-0.5 bg-muted rounded text-xs">{std.scheme}</span>
                        </td>
                        <td className="py-2 pr-4">
                          <span className={cn("px-2 py-0.5 rounded text-xs", std.mandatory ? "bg-success-500/10 text-success-600" : "bg-warning-500/10 text-warning-600")}>
                            {std.mandatory ? "Yes" : "No"}
                          </span>
                        </td>
                        <td className="py-2 text-muted-foreground">{std.clause_summary}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Fee Estimates */}
          {result.estimated_fees.length > 0 && (
            <div className="bg-card border rounded-xl p-5">
              <h2 className="text-lg font-semibold flex items-center gap-2 mb-4">
                <IndianRupee className="w-5 h-5 text-primary" />
                Estimated Fees (INR)
              </h2>
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {result.estimated_fees.map((fee, i) => (
                  <div key={i} className="bg-muted/50 rounded-lg p-4">
                    <p className="font-medium">{fee.fee_name.replace(/_/g, " ")}</p>
                    <p className="text-2xl font-bold text-primary">₹{fee.amount_inr.toLocaleString()}</p>
                    <p className="text-xs text-muted-foreground mt-1">{fee.description}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Testing Labs */}
          {result.testing_labs.length > 0 && (
            <div className="bg-card border rounded-xl p-5">
              <h2 className="text-lg font-semibold flex items-center gap-2 mb-4">
                <MapPin className="w-5 h-5 text-primary" />
                Nearby BIS-Recognized Testing Labs ({result.testing_labs.length})
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b text-left text-muted-foreground">
                      <th className="pb-2 pr-4">Lab Name</th>
                      <th className="pb-2 pr-4">Location</th>
                      <th className="pb-2 pr-4">IS Codes Covered</th>
                      <th className="pb-2">NABL</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.testing_labs.slice(0, 15).map((lab, i) => (
                      <tr key={i} className="border-b last:border-0">
                        <td className="py-2 pr-4 font-medium">{lab.lab_name}</td>
                        <td className="py-2 pr-4">{lab.city}, {lab.state}</td>
                        <td className="py-2 pr-4 text-muted-foreground">{lab.is_codes_covered.slice(0, 3).join(", ")}{lab.is_codes_covered.length > 3 ? "..." : ""}</td>
                        <td className="py-2">
                          <span className={cn("px-2 py-0.5 rounded text-xs", lab.nabl_accredited ? "bg-success-500/10 text-success-600" : "bg-muted text-muted-foreground")}>
                            {lab.nabl_accredited ? "Accredited" : "Not Accredited"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {result.testing_labs.length > 15 && (
                <p className="text-xs text-muted-foreground mt-2 text-center">
                  Showing 15 of {result.testing_labs.length} labs
                </p>
              )}
            </div>
          )}

          {/* Timeline & Next Steps */}
          <div className="grid md:grid-cols-2 gap-4">
            <div className="bg-card border rounded-xl p-5">
              <h2 className="text-lg font-semibold flex items-center gap-2 mb-3">
                <Clock className="w-5 h-5 text-primary" />
                Estimated Timeline
              </h2>
              <p className="text-2xl font-bold text-primary">{result.timeline_days} days</p>
              <p className="text-sm text-muted-foreground mt-1">For complete certification process</p>
            </div>

            <div className="bg-card border rounded-xl p-5">
              <h2 className="text-lg font-semibold flex items-center gap-2 mb-3">
                <CheckCircle className="w-5 h-5 text-primary" />
                Next Steps
              </h2>
              <ol className="space-y-2">
                {result.next_steps.map((step, i) => (
                  <li key={i} className="text-sm text-muted-foreground flex items-start gap-2">
                    <span className="flex-shrink-0 w-5 h-5 rounded-full bg-primary/10 text-primary text-xs flex items-center justify-center font-medium">
                      {i + 1}
                    </span>
                    {step}
                  </li>
                ))}
              </ol>
            </div>
          </div>

          {/* Download Button */}
          <div className="flex justify-center pt-4 border-t">
            <button
              onClick={handleDownload}
              className="flex items-center gap-2 px-6 py-3 bg-primary text-primary-foreground rounded-lg hover:bg-primary/90 transition-colors"
            >
              <Download className="w-5 h-5" />
              Download PDF Report
            </button>
          </div>
        </div>
      )}
    </div>
  );
}