"use client";

import React from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface ResponsePanelProps {
    latency?: string;
    tokenCount?: string;
    confidence?: string;
}

export function ResponsePanel({ latency = "340ms", tokenCount = "128 tokens", confidence = "98.4%" }: ResponsePanelProps) {
    return (
        <Card className="shadow-xs">
            <CardHeader>
                <CardTitle className="text-sm font-bold">Execution Metrics</CardTitle>
                <CardDescription>Real-time telemetry for the latest inference call.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
                <div className="flex items-center justify-between p-2.5 border rounded-lg bg-muted/20">
                    <span className="text-muted-foreground font-medium">Response Latency</span>
                    <span className="font-mono font-semibold">{latency}</span>
                </div>
                <div className="flex items-center justify-between p-2.5 border rounded-lg bg-muted/20">
                    <span className="text-muted-foreground font-medium">Tokens Used</span>
                    <span className="font-mono font-semibold">{tokenCount}</span>
                </div>
                <div className="flex items-center justify-between p-2.5 border rounded-lg bg-muted/20">
                    <span className="text-muted-foreground font-medium">RAG Confidence Score</span>
                    <Badge className="bg-emerald-600 text-white text-[10px]">{confidence}</Badge>
                </div>
            </CardContent>
        </Card>
    );
}