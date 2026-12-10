"use client";

import { Factory, User, GraduationCap } from "lucide-react";
import { cn } from "@/lib/utils";

interface PersonaSelectorProps {
  value: "msme" | "consumer" | "student";
  onChange: (value: "msme" | "consumer" | "student") => void;
  compact?: boolean;
}

const PERSONAS = [
  {
    id: "msme",
    label: "MSME / Manufacturer",
    description: "Certification, compliance, schemes",
    icon: Factory,
  },
  {
    id: "consumer",
    label: "Consumer",
    description: "Hallmarking, complaints, rights",
    icon: User,
  },
  {
    id: "student",
    label: "Student / Researcher",
    description: "Standards lookup, clause details",
    icon: GraduationCap,
  },
] as const;

export function PersonaSelector({ value, onChange, compact = false }: PersonaSelectorProps) {
  return (
    <div className={cn("space-y-2")}>
      {!compact && (
        <label className="text-xs font-medium text-muted-foreground uppercase tracking-wider">
          User Persona
        </label>
      )}
      <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Select persona">
        {PERSONAS.map((persona) => {
          const Icon = persona.icon;
          const isSelected = value === persona.id;

          return (
            <button
              key={persona.id}
              type="button"
              role="radio"
              aria-checked={isSelected}
              onClick={() => onChange(persona.id as any)}
              className={cn(
                "relative p-3 rounded-xl border-2 transition-all text-left btn-tactile",
                isSelected
                  ? "border-primary bg-primary/10 shadow-[0_0_0_2px_hsl(var(--primary)/0.2)]"
                  : "border-border/50 hover:border-primary/40 hover:bg-primary/5",
                compact && "p-2"
              )}
            >
              <div className="flex items-center gap-2">
                <div className={cn("w-8 h-8 rounded-lg flex items-center justify-center", isSelected ? "bg-primary/15" : "bg-muted")}>
                  <Icon className={cn("w-5 h-5", isSelected ? "text-primary" : "text-muted-foreground")} />
                </div>
                {!compact && (
                  <div className="flex-1 min-w-0">
                    <p className={cn("text-sm font-medium truncate", isSelected ? "text-primary" : "text-foreground")}>
                      {persona.label}
                    </p>
                    <p className={cn("text-xs truncate", isSelected ? "text-primary/80" : "text-muted-foreground")}>
                      {persona.description}
                    </p>
                  </div>
                )}
              </div>
              {isSelected && (
                <span className="absolute -top-1 -right-1 w-5 h-5 bg-primary text-primary-foreground rounded-full flex items-center justify-center text-xs font-bold">
                  ✓
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}