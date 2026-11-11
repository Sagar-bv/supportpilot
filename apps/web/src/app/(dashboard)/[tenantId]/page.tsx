"use client";

import React, { useState } from "react";
import { useParams } from "next/navigation";
import { Bot, Sparkles, LayoutDashboard, Users, Clock, ShieldCheck, ArrowUpRight } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export default function TenantOverviewPage() {
    const params = useParams();
    const tenantId = (params?.tenantId as string) || "default-tenant";

    const stats = [
        { title: "Tenant Conversations", value: "342", change: "+8.4%", icon: Users },
        { title: "AI Deflection Rate", value: "81.2%", change: "+2.5%", icon: Bot },
        { title: "Avg Resolution Time", value: "3m 45s", change: "-15s", icon: Clock },
        { title: "Active RAG Index", value: "18 Docs", change: "Synced", icon: ShieldCheck },
    ];

    return (
        <div className="space-y-8">
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                <div>
                    <div className="flex items-center gap-2 mb-1">
                        <Badge variant="outline" className="text-xs uppercase font-mono bg-muted/50">
                            Tenant Scope: {tenantId}
                        </Badge>
                    </div>
                    <h1 className="text-2xl font-bold tracking-tight">Workspace Overview</h1>
                    <p className="text-sm text-muted-foreground">
                        Viewing telemetry, RAG indexes, and analytics isolated for tenant <span className="font-semibold text-foreground">{tenantId}</span>.
                    </p>
                </div>
            </div>

            {/* Stats Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {stats.map((stat, i) => {
                    const Icon = stat.icon;
                    return (
                        <Card key={i} className="shadow-xs">
                            <CardHeader className="flex flex-row items-center justify-between pb-2">
                                <CardTitle className="text-sm font-medium text-muted-foreground">
                                    {stat.title}
                                </CardTitle>
                                <Icon className="h-4 w-4 text-muted-foreground" />
                            </CardHeader>
                            <CardContent>
                                <div className="text-2xl font-bold">{stat.value}</div>
                                <p className="text-xs text-emerald-600 mt-1 flex items-center gap-1 font-medium">
                                    {stat.change} vs last period
                                </p>
                            </CardContent>
                        </Card>
                    );
                })}
            </div>

            {/* Tenant Context Details */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card className="shadow-xs">
                    <CardHeader>
                        <CardTitle className="text-lg">Tenant Isolation Status</CardTitle>
                        <CardDescription>Multi-tenant database boundaries and security policies.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4 text-xs text-muted-foreground">
                        <div className="flex items-center justify-between p-3 border rounded-lg bg-muted/20">
                            <span className="font-medium text-foreground">Row-Level Security (RLS)</span>
                            <Badge className="bg-emerald-600 text-white text-[10px]">Enforced</Badge>
                        </div>
                        <div className="flex items-center justify-between p-3 border rounded-lg bg-muted/20">
                            <span className="font-medium text-foreground">Vector Namespace</span>
                            <span className="font-mono text-[11px]">tenant_{tenantId}_vectors</span>
                        </div>
                    </CardContent>
                </Card>

                <Card className="shadow-xs">
                    <CardHeader>
                        <CardTitle className="text-lg">Quick Actions</CardTitle>
                        <CardDescription>Manage workspace settings for this tenant scope.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-3">
                        <div className="flex items-center justify-between p-3 border rounded-lg hover:bg-muted/50 transition-colors">
                            <div className="flex items-center gap-3">
                                <Bot className="h-4 w-4 text-primary" />
                                <span className="text-sm font-medium">Test Tenant Playground</span>
                            </div>
                            <ArrowUpRight className="h-4 w-4 text-muted-foreground" />
                        </div>
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}