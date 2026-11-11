"use client";

import React, { useState } from "react";
import { Code, Copy, Check } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

export function WidgetSettings() {
    const [copied, setCopied] = useState(false);

    const snippet = `<script src="https://supportpilot.io/widget.js" data-tenant-id="acme-corp" async></script>`;

    const handleCopy = () => {
        navigator.clipboard.writeText(snippet);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    return (
        <Card className="shadow-xs">
            <CardHeader>
                <CardTitle className="text-lg">Embeddable Chat Widget</CardTitle>
                <CardDescription>Add the AI support widget to your external website or app.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
                <div className="space-y-2">
                    <label className="text-xs font-medium text-foreground flex items-center gap-1.5">
                        <Code className="h-3.5 w-3.5 text-primary" /> Embed Script Snippet
                    </label>
                    <div className="relative bg-muted p-3 rounded-lg border font-mono text-[11px] text-foreground flex items-center justify-between">
                        <span className="truncate pr-4">{snippet}</span>
                        <Button
                            variant="outline"
                            size="sm"
                            className="h-7 text-xs gap-1 shrink-0 bg-background"
                            onClick={handleCopy}
                        >
                            {copied ? <Check className="h-3 w-3 text-emerald-600" /> : <Copy className="h-3 w-3" />}
                            {copied ? "Copied" : "Copy"}
                        </Button>
                    </div>
                </div>
                <p className="text-xs text-muted-foreground">
                    Paste this script tag just before the closing <code className="font-mono text-[11px]">&lt;/body&gt;</code> tag of your HTML.
                </p>
            </CardContent>
        </Card>
    );
}