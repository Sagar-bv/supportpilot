"use client";

import React from "react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";

export function AnalyticsOverview() {
    return (
        <Card className="shadow-xs">
            <CardHeader>
                <CardTitle className="text-lg">AI Resolution Performance</CardTitle>
                <CardDescription>Overview of autonomous containment vs human handoffs.</CardDescription>
            </CardHeader>
            <CardContent className="h-[280px] flex items-center justify-center border border-dashed rounded-lg bg-muted/20 text-muted-foreground text-xs">
                [Autonomous Resolution Rate: 84.2% — Interactive Analytics Chart Placeholder]
            </CardContent>
        </Card>
    );
}