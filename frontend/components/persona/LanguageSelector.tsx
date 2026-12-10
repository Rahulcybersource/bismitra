"use client";

import { Globe, Check } from "lucide-react";
import { cn } from "@/lib/utils";

export type SupportedLanguageCode =
  | "en"
  | "hi"
  | "ta"
  | "bn"
  | "mr"
  | "gu"
  | "kn"
  | "ml"
  | "te"
  | "pa"
  | "or"
  | "as"
  | "ur"
  | "ks"
  | "sa"
  | "mai"
  | "kok"
  | "doi"
  | "mni"
  | "ne"
  | "sd"
  | "sat"
  | "brx";

interface LanguageOption {
  code: SupportedLanguageCode;
  label: string;
  native: string;
  flag: string;
  isTopLanguage: boolean;
}

const ALL_LANGUAGES: LanguageOption[] = [
  // Top languages (quick access)
  { code: "en", label: "English", native: "English", flag: "🇮🇳", isTopLanguage: true },
  { code: "hi", label: "Hindi", native: "हिंदी", flag: "🇮🇳", isTopLanguage: true },
  { code: "ta", label: "Tamil", native: "தமிழ்", flag: "🇮🇳", isTopLanguage: true },
  { code: "bn", label: "Bengali", native: "বাংলা", flag: "🇮🇳", isTopLanguage: true },
  { code: "mr", label: "Marathi", native: "मराठी", flag: "🇮🇳", isTopLanguage: true },
  { code: "gu", label: "Gujarati", native: "ગુજરાતી", flag: "🇮🇳", isTopLanguage: true },
  { code: "kn", label: "Kannada", native: "ಕನ್ನಡ", flag: "🇮🇳", isTopLanguage: true },
  { code: "ml", label: "Malayalam", native: "മലയാളം", flag: "🇮🇳", isTopLanguage: true },
  { code: "te", label: "Telugu", native: "తెలుగు", flag: "🇮🇳", isTopLanguage: true },
  { code: "pa", label: "Punjabi", native: "ਪੰਜਾਬੀ", flag: "🇮🇳", isTopLanguage: true },
  { code: "or", label: "Odia", native: "ଓଡ଼ିଆ", flag: "🇮🇳", isTopLanguage: true },
  { code: "as", label: "Assamese", native: "অসমীয়া", flag: "🇮🇳", isTopLanguage: true },
  { code: "ur", label: "Urdu", native: "اردو", flag: "🇮🇳", isTopLanguage: true },
  // Remaining scheduled languages
  { code: "ks", label: "Kashmiri", native: "کٲشُر", flag: "🇮🇳", isTopLanguage: false },
  { code: "sa", label: "Sanskrit", native: "संस्कृतम्", flag: "🇮🇳", isTopLanguage: false },
  { code: "mai", label: "Maithili", native: "मैथिली", flag: "🇮🇳", isTopLanguage: false },
  { code: "kok", label: "Konkani", native: "कोंकणी", flag: "🇮🇳", isTopLanguage: false },
  { code: "doi", label: "Dogri", native: "डोगरी", flag: "🇮🇳", isTopLanguage: false },
  { code: "mni", label: "Manipuri", native: "মেইতেই", flag: "🇮🇳", isTopLanguage: false },
  { code: "ne", label: "Nepali", native: "नेपाली", flag: "🇮🇳", isTopLanguage: false },
  { code: "sd", label: "Sindhi", native: "سنڌي", flag: "🇮🇳", isTopLanguage: false },
  { code: "sat", label: "Santali", native: "ᱥᱟᱱᱛᱟᱲᱤ", flag: "🇮🇳", isTopLanguage: false },
  { code: "brx", label: "Bodo", native: "बड़ो", flag: "🇮🇳", isTopLanguage: false },
] as const;

interface LanguageSelectorProps {
  value: SupportedLanguageCode;
  onChange: (value: SupportedLanguageCode) => void;
  compact?: boolean;
  showAll?: boolean;
}

export function LanguageSelector({
  value,
  onChange,
  compact = false,
  showAll = true,
}: LanguageSelectorProps) {
  const topLanguages = ALL_LANGUAGES.filter((l) => l.isTopLanguage);
  const otherLanguages = ALL_LANGUAGES.filter((l) => !l.isTopLanguage);
  const displayLanguages = showAll ? ALL_LANGUAGES : topLanguages;

  return (
    <div className={cn("space-y-2")}>
      {!compact && (
        <label className="text-xs font-medium text-muted-foreground uppercase tracking-wider flex items-center gap-1">
          <Globe className="w-3 h-3 text-primary" />
          Language ({ALL_LANGUAGES.length})
        </label>
      )}
      <div className="space-y-1" role="radiogroup" aria-label="Select language">
        {/* Top languages section */}
        <div className="space-y-1">
          {topLanguages.map((lang) => (
            <LanguageButton
              key={lang.code}
              lang={lang}
              isSelected={value === lang.code}
              onChange={onChange}
              compact={compact}
            />
          ))}
        </div>

        {/* Other languages in collapsible section */}
        {showAll && otherLanguages.length > 0 && (
          <div className="space-y-1 pt-2 border-t border-border/30">
            <p className="text-xs text-muted-foreground uppercase tracking-wider px-1">
              All Scheduled Languages
            </p>
            {otherLanguages.map((lang) => (
              <LanguageButton
                key={lang.code}
                lang={lang}
                isSelected={value === lang.code}
                onChange={onChange}
                compact={compact}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

interface LanguageButtonProps {
  lang: LanguageOption;
  isSelected: boolean;
  onChange: (value: SupportedLanguageCode) => void;
  compact: boolean;
}

function LanguageButton({ lang, isSelected, onChange, compact }: LanguageButtonProps) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={isSelected}
      onClick={() => onChange(lang.code)}
      className={cn(
        "w-full p-2 rounded-xl border transition-all text-left flex items-center gap-2 btn-tactile",
        isSelected
          ? "border-primary bg-primary/10 shadow-[0_0_0_2px_hsl(var(--primary)/0.2)]"
          : "border-border/50 hover:border-primary/40 hover:bg-primary/5",
        compact && "py-1.5"
      )}
    >
      <span className="text-lg">{lang.flag}</span>
      <div className="flex-1 min-w-0">
        <p className={cn("text-sm font-medium truncate", isSelected ? "text-primary" : "text-foreground")}>
          {lang.label}
        </p>
        <p className={cn("text-xs truncate", isSelected ? "text-primary/80" : "text-muted-foreground")}>
          {lang.native}
        </p>
      </div>
      {isSelected && <Check className="w-4 h-4 text-primary" />}
    </button>
  );
}

// Export for use in other components
export { ALL_LANGUAGES };
export type { LanguageOption };