"use client";

import React from "react";
import { MessageSquare, Zap, Clock, ShieldCheck } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function MetricsCards() {
    const metrics = [
        { title: "Total Inquiries", value: "1,482", change: "+12.4%", icon: MessageSquare },
        { title: "AI Containment Rate", value: "84.2%", change: "+3.1%", icon: Zap },
        { title: "Avg First Response", value: "1.4s", change: "-0.2s", icon: Clock },
        { title: "CSAT Score", value: "4.8 / 5.0", change: "+0.1", icon: ShieldCheck },
    ];

    return (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {metrics.map((m, i) => {
                const Icon = m.icon;
                return (
                    <Card key={i} className="shadow-xs">
                        <CardHeader className="flex flex-row items-center justify-between pb-2">
                            <CardTitle className="text-xs font-medium text-muted-foreground">{m.title}</CardTitle>
                            <Icon className="h-4 w-4 text-muted-foreground" />
                        </CardHeader>
                        <CardContent>
                            <div className="text-2xl font-bold">{m.value}</div>
                            <p className="text-[11px] text-emerald-600 font-medium mt-1">{m.change} vs last month</p>
                        </CardContent>
                    </Card>
                );
            })}
        </div>
    );
}