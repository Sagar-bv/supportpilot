"use client";

import React from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";

export function AnalyticsCharts() {
    return (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="shadow-xs">
                <CardHeader>
                    <CardTitle className="text-sm font-bold">Vector RAG Latency Trends</CardTitle>
                    <CardDescription>Retrieval and embedding generation duration over time.</CardDescription>
                </CardHeader>
                <CardContent className="h-[240px] flex items-center justify-center border border-dashed rounded-lg bg-muted/20 text-muted-foreground text-xs">
                    [Latency Distribution Chart Placeholder]
                </CardContent>
            </Card>

            <Card className="shadow-xs">
                <CardHeader>
                    <CardTitle className="text-sm font-bold">Token Consumption & Costs</CardTitle>
                    <CardDescription>LLM token usage breakdown per tenant namespace.</CardDescription>
                </CardHeader>
                <CardContent className="h-[240px] flex items-center justify-center border border-dashed rounded-lg bg-muted/20 text-muted-foreground text-xs">
                    [Token Usage Bar Chart Placeholder]
                </CardContent>
            </Card>
        </div>
    );
}