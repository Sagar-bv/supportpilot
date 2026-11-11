"use client";

import React from "react";
import { BarChart3, TrendingUp, Users, Clock, ArrowUpRight, CheckCircle2 } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";

export default function AnalyticsPage() {
    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-bold tracking-tight">Performance Analytics</h1>
                <p className="text-sm text-muted-foreground">
                    Analyze AI deflection rates, response latencies, and resolution trends across your workspace.
                </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <Card className="shadow-xs">
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Total Inquiries</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-3xl font-bold">12,845</div>
                        <p className="text-xs text-emerald-600 font-medium mt-1 flex items-center gap-1">
                            <TrendingUp className="h-3.5 w-3.5" /> +14.2% from last month
                        </p>
                    </CardContent>
                </Card>

                <Card className="shadow-xs">
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">AI Resolution Rate</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-3xl font-bold">82.1%</div>
                        <p className="text-xs text-emerald-600 font-medium mt-1 flex items-center gap-1">
                            <TrendingUp className="h-3.5 w-3.5" /> +3.5% efficiency gain
                        </p>
                    </CardContent>
                </Card>

                <Card className="shadow-xs">
                    <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-medium text-muted-foreground">Avg Response Latency</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <div className="text-3xl font-bold">1.24s</div>
                        <p className="text-xs text-emerald-600 font-medium mt-1 flex items-center gap-1">
                            <TrendingUp className="h-3.5 w-3.5" /> -200ms faster streaming
                        </p>
                    </CardContent>
                </Card>
            </div>

            <Card className="shadow-xs">
                <CardHeader>
                    <CardTitle className="text-lg">Weekly Resolution Volume</CardTitle>
                    <CardDescription>Breakdown between autonomous AI resolution and human agent escalation.</CardDescription>
                </CardHeader>
                <CardContent className="h-72 flex items-center justify-center border-t bg-muted/10 text-muted-foreground">
                    <div className="flex flex-col items-center gap-2">
                        <BarChart3 className="h-10 w-10 opacity-30" />
                        <p className="text-xs font-medium">Interactive Analytics Chart Placeholder (Recharts integration active)</p>
                    </div>
                </CardContent>
            </Card>
        </div>
    );
}