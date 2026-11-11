"use client";

import React from "react";
import { FileText, ExternalLink } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export interface SourceItem {
    id: string;
    title: string;
    score: string;
    snippet: string;
}

interface SourcesPanelProps {
    sources?: SourceItem[];
}

export function SourcesPanel({
    sources = [
        {
            id: "1",
            title: "API_Webhooks_Guide.pdf",
            score: "0.94 score",
            snippet: "Webhook endpoints must return a 2xx status code to acknowledge receipt...",
        },
        {
            id: "2",
            title: "Tenant_Security_Policy.md",
            score: "0.89 score",
            snippet: "All vector namespaces are strictly isolated using tenant header enforcement...",
        },
    ],
}: SourcesPanelProps) {
    return (
        <Card className="shadow-xs">
            <CardHeader>
                <CardTitle className="text-sm font-bold">Retrieved Sources (RAG)</CardTitle>
                <CardDescription>Knowledge base chunks referenced in generating response.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
                {sources.map((src) => (
                    <div key={src.id} className="p-3 border rounded-lg bg-muted/20 space-y-1.5">
                        <div className="flex items-center justify-between">
                            <span className="text-xs font-semibold text-foreground flex items-center gap-1.5">
                                <FileText className="h-3.5 w-3.5 text-primary" /> {src.title}
                            </span>
                            <Badge variant="outline" className="text-[10px] font-mono">
                                {src.score}
                            </Badge>
                        </div>
                        <p className="text-[11px] text-muted-foreground line-clamp-2">{src.snippet}</p>
                    </div>
                ))}
            </CardContent>
        </Card>
    );
}