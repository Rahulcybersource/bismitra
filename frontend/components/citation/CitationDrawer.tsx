"use client";

import { useState } from "react";
import { X, FileText, Scale, ExternalLink, ChevronDown, ChevronUp } from "lucide-react";

interface Citation {
  source_type?: string;
  doc_title?: string;
  is_code?: string;
  clause_no?: string;
  page_no?: number;
  source_url?: string;
  snippet?: string;
  score?: number;
}

interface CitationDrawerProps {
  citations: Citation[];
  isOpen: boolean;
  onClose: () => void;
}

export function CitationDrawer({ citations, isOpen, onClose }: CitationDrawerProps) {
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);

  if (!isOpen) return null;

  return (
    <div className="flex flex-col h-full bg-background citation-drawer">
      {/* Header */}
      <div className="p-4 border-b border-border/50 bg-card/80 backdrop-blur-sm sticky top-0 z-10 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-primary/10 flex items-center justify-center">
            <Scale className="w-5 h-5 text-primary" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-foreground">Citation Inspector</h2>
            <p className="text-xs text-muted-foreground">
              {citations.length} source{citations.length !== 1 ? "s" : ""} found
            </p>
          </div>
        </div>
        <button
          onClick={onClose}
          className="p-2 hover:bg-muted rounded-lg transition-colors text-muted-foreground hover:text-foreground"
          aria-label="Close citation drawer"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {citations.length === 0 ? (
          <div className="text-center py-16 text-muted-foreground">
            <div className="w-16 h-16 mx-auto mb-4 opacity-20 rounded-full bg-muted flex items-center justify-center">
              <FileText className="w-8 h-8" />
            </div>
            <p className="text-sm font-medium text-foreground">No citations yet</p>
            <p className="text-xs mt-1">Ask a question to see source documents</p>
          </div>
        ) : (
          <div>
            {citations.map((citation, index) => (
              <div
                key={index}
                className="bg-card border border-border/50 rounded-xl p-4 transition-all hover:border-primary/30"
              >
                {/* Citation Header */}
                <div className="flex items-start justify-between gap-3 mb-3">
                  <div className="flex items-center gap-3 flex-1 min-w-0">
                    <span className="flex-shrink-0 w-7 h-7 rounded-full bg-primary/15 flex items-center justify-center text-primary text-xs font-mono font-bold">
                      {index + 1}
                    </span>
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-foreground truncate">
                        {citation.doc_title || "Untitled Document"}
                      </p>
                      <div className="flex items-center gap-2 mt-1 flex-wrap">
                        {citation.is_code && (
                          <span className="px-2 py-0.5 bg-primary/10 text-primary text-xs rounded font-mono border border-primary/20">
                            {citation.is_code}
                          </span>
                        )}
                        {citation.clause_no && (
                          <span className="px-2 py-0.5 bg-secondary text-secondary-foreground text-xs rounded border border-border">
                            Clause {citation.clause_no}
                          </span>
                        )}
                        {citation.page_no && (
                          <span className="px-2 py-0.5 bg-secondary text-secondary-foreground text-xs rounded border border-border">
                            Page {citation.page_no}
                          </span>
                        )}
                        {citation.score && (
                          <span className="px-2 py-0.5 bg-accent/10 text-accent text-xs rounded border border-accent/20 font-mono">
                            {Math.round(citation.score * 100)}%
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  <button
                    onClick={() => setExpandedIndex(expandedIndex === index ? null : index)}
                    className="flex-shrink-0 p-1.5 hover:bg-muted rounded-lg transition-colors text-muted-foreground hover:text-foreground"
                    aria-label={expandedIndex === index ? "Collapse" : "Expand"}
                  >
                    {expandedIndex === index ? (
                      <ChevronUp className="w-5 h-5" />
                    ) : (
                      <ChevronDown className="w-5 h-5" />
                    )}
                  </button>
                </div>

                {/* Expanded Content */}
                {(expandedIndex === index || citation.snippet) && (
                  <div className={`overflow-hidden transition-all duration-200 ${expandedIndex === index ? "max-h-64 opacity-100" : "max-h-0 opacity-0"}`}>
                    <div className="pt-3 border-t border-border/30">
                      {citation.snippet && (
                        <div className="mb-3">
                          <p className="text-xs text-muted-foreground mb-1">Relevant excerpt:</p>
                          <p className="text-sm text-muted-foreground/80 italic bg-muted/50 p-3 rounded-lg border border-border/30">
                            {citation.snippet}
                          </p>
                        </div>
                      )}
                      <div className="flex items-center gap-2 flex-wrap">
                        {citation.source_url && (
                          <a
                            href={citation.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-accent bg-accent/10 border border-accent/20 rounded-lg hover:bg-accent/20 transition-colors"
                          >
                            <ExternalLink className="w-3.5 h-3.5" />
                            View Source
                          </a>
                        )}
                        {citation.source_type && (
                          <span className="px-2 py-1 text-xs text-muted-foreground bg-muted rounded border border-border">
                            {citation.source_type}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}