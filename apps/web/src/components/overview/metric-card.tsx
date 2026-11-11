"use client";

import React from "react";
import { LucideIcon } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface MetricCardProps {
    title: string;
    value: string;
    change: string;
    isPositive?: boolean;
    icon: LucideIcon;
}

export function MetricCard({ title, value, change, isPositive = true, icon: Icon }: MetricCardProps) {
    return (
        <Card className="shadow-xs">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
                <Icon className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
                <div className="text-2xl font-bold">{value}</div>
                <p className={`text-xs mt-1 flex items-center gap-1 font-medium ${isPositive ? "text-emerald-600" : "text-destructive"}`}>
                    {change} vs last period
                </p>
            </CardContent>
        </Card>
    );
}