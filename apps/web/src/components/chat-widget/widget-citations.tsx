"use client";

import React from "react";
import { FileText, ExternalLink } from "lucide-react";

interface Citation {
    id: string;
    title: string;
    relevance: string;
}

interface WidgetCitationsProps {
    citations: Citation[];
}

export function WidgetCitations({ citations }: WidgetCitationsProps) {
    if (!citations || citations.length === 0) return null;

    return (
        <div className="mt-2 pt-2 border-t border-border/50 space-y-1.5">
            <span className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">
                Sources Referenced
            </span>
            <div className="space-y-1">
                {citations.map((c) => (
                    <div key={c.id} className="flex items-center justify-between text-[11px] bg-background/60 p-1.5 rounded border">
                        <span className="flex items-center gap-1 font-medium truncate pr-2">
                            <FileText className="h-3 w-3 text-primary shrink-0" />
                            <span className="truncate">{c.title}</span>
                        </span>
                        <span className="text-[9px] font-mono text-muted-foreground shrink-0">{c.relevance}</span>
                    </div>
                ))}
            </div>
        </div>
    );
}