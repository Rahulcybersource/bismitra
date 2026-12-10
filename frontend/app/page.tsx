"use client";

import { useState, useCallback } from "react";
import { ChatInterface } from "@/components/chat/ChatInterface";
import { CitationDrawer } from "@/components/citation/CitationDrawer";
import { PersonaSelector } from "@/components/persona/PersonaSelector";
import { LanguageSelector, type SupportedLanguageCode } from "@/components/persona/LanguageSelector";
import { ComplianceChecker } from "@/components/compliance/ComplianceChecker";
import { ManasGateway } from "@/components/manas/ManasGateway";
import { NablLabLocator } from "@/components/labs/NablLabLocator";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { Scale, Menu, X, ChevronDown, MessageSquare, FileCheck, Shield, MapPin } from "lucide-react";

const PERSONA_LABELS = {
  msme: "MSME / Manufacturer",
  consumer: "Consumer",
  student: "Student / Researcher",
};

type ActiveTab = "chat" | "compliance" | "manas" | "labs";

export default function HomePage() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("chat");
  const handleTabChange = useCallback((value: string) => {
    setActiveTab(value as ActiveTab);
  }, []);
  const [isCitationOpen, setIsCitationOpen] = useState(false);
  const [citations, setCitations] = useState<any[]>([]);
  const [persona, setPersona] = useState<"msme" | "consumer" | "student">("msme");
  const [language, setLanguage] = useState<SupportedLanguageCode>("en");
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  const handleCitationsUpdate = useCallback((newCitations: any[]) => {
    setCitations(newCitations);
    if (newCitations.length > 0) {
      setIsCitationOpen(true);
    }
  }, []);

  const tabs = [
    { value: "chat", label: "Helpdesk Chat", icon: MessageSquare },
    { value: "compliance", label: "Compliance Checker", icon: FileCheck },
    { value: "manas", label: "MANAS Gateway", icon: Shield },
    { value: "labs", label: "NABL Lab Locator", icon: MapPin },
  ];

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      {/* Left Sidebar - Persona & Language */}
      <aside className="w-64 border-r border-border/50 bg-card/80 backdrop-blur-sm flex flex-col hidden lg:flex">
        {/* Logo/Header */}
        <div className="p-4 border-b border-border/50">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary/15 flex items-center justify-center">
              <Scale className="w-6 h-6 text-primary" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-foreground">BIS Mitra</h1>
              <p className="text-xs text-muted-foreground">AI Assistant for Indian Standards</p>
            </div>
          </div>
        </div>

        {/* Controls */}
        <div className="flex-1 p-4 space-y-6 overflow-y-auto">
          <PersonaSelector value={persona} onChange={setPersona} />
          <LanguageSelector value={language} onChange={setLanguage} />
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-border/50">
          <p className="text-xs text-muted-foreground">Data sourced from BIS Portal, ManakOnline, BIS Care</p>
          <p className="mt-1 text-xs text-muted-foreground">
            For official use, visit{" "}
            <a href="https://www.bis.gov.in" target="_blank" rel="noopener" className="text-primary hover:underline">
              bis.gov.in
            </a>
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col overflow-hidden relative">
        {/* Top Bar - Tab Navigation */}
        <header className="border-b border-border/50 bg-card/80 backdrop-blur-sm px-4 py-3 sticky top-0 z-20">
          <div className="max-w-4xl mx-auto">
            <Tabs value={activeTab} onValueChange={handleTabChange} className="w-full">
              <TabsList className="grid w-full grid-cols-4 bg-muted p-1 rounded-lg">
                {tabs.map((tab) => (
                  <TabsTrigger
                    key={tab.value}
                    value={tab.value}
                    className="data-[state=active]:bg-primary data-[state=active]:text-primary-foreground data-[state=active]:shadow-tactile"
                  >
                    <span className="flex items-center gap-2">
                      <tab.icon className="w-4 h-4" />
                      {tab.label}
                    </span>
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>
          </div>
        </header>

        {/* Tab Content */}
        <div className="flex-1 flex overflow-hidden relative">
          {activeTab === "chat" && (
            <ChatInterface
              persona={persona}
              language={language}
              onCitationsUpdate={handleCitationsUpdate}
            />
          )}

          {activeTab === "compliance" && (
            <ComplianceChecker
              persona={persona}
              language={language}
            />
          )}

          {activeTab === "manas" && (
            <ManasGateway
              persona={persona}
              language={language}
            />
          )}

          {activeTab === "labs" && (
            <NablLabLocator
              persona={persona}
              language={language}
            />
          )}
        </div>
      </main>

      {/* Right Drawer - Citation Inspector */}
      <aside
        className={`fixed right-0 top-0 h-full w-96 lg:w-[400px] bg-card border-l border-border/50 shadow-tactile-lg transform transition-transform duration-300 z-50 citation-drawer ${isCitationOpen ? "translate-x-0" : "translate-x-full"}`}
        aria-label="Citation Inspector"
      >
        <CitationDrawer
          citations={citations}
          isOpen={isCitationOpen}
          onClose={() => setIsCitationOpen(false)}
        />
      </aside>

      {/* Mobile Menu Button */}
      <button
        className="lg:hidden fixed bottom-4 right-4 z-50 w-12 h-12 rounded-full bg-primary text-primary-foreground shadow-tactile flex items-center justify-center transition-transform hover:scale-105 active:scale-95"
        onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
        aria-label="Open settings"
      >
        {isMobileMenuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
      </button>

      {/* Mobile Persona/Language Sheet */}
      {isMobileMenuOpen && (
        <div className="lg:hidden fixed inset-0 z-40 flex items-end">
          <div className="absolute inset-0 bg-black/50" onClick={() => setIsMobileMenuOpen(false)} />
          <div className="relative w-full bg-card border-t border-border/50 rounded-t-2xl shadow-tactile-lg p-4 pb-safe max-h-[70vh] overflow-y-auto animate-slide-in">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-foreground">Settings</h2>
              <button
                onClick={() => setIsMobileMenuOpen(false)}
                className="p-2 hover:bg-muted rounded-lg transition-colors text-muted-foreground"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="space-y-6">
              <PersonaSelector value={persona} onChange={setPersona} />
              <LanguageSelector value={language} onChange={setLanguage} />
            </div>
          </div>
        </div>
      )}

      {/* Mobile Tab Indicator */}
      <div className="lg:hidden fixed bottom-20 left-4 right-4 z-30">
        <div className="max-w-4xl mx-auto bg-card/90 backdrop-blur-sm border border-border/50 rounded-xl p-2 shadow-tactile">
          <div className="flex items-center justify-center gap-4 text-sm flex-wrap">
            {tabs.map((tab) => (
              <span
                key={tab.value}
                className={`px-3 py-1.5 rounded-lg transition-colors ${
                  activeTab === tab.value
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground"
                }`}
              >
                {tab.label}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}