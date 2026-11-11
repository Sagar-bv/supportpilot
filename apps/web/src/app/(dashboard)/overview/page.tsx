"use client";

import React from "react";
import {
    Bot,
    LifeBuoy,
    FileText,
    TrendingUp,
    Users,
    Clock,
    CheckCircle2,
    ArrowUpRight
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import Link from "next/link";

export default function OverviewPage() {
    const stats = [
        { title: "Total Conversations", value: "1,284", change: "+12.3%", icon: Users },
        { title: "AI Deflection Rate", value: "78.4%", change: "+4.1%", icon: Bot },
        { title: "Avg. Resolution Time", value: "4m 12s", change: "-30s", icon: Clock },
        { title: "Active Tickets", value: "24", change: "-2", icon: LifeBuoy },
    ];

    return (
        <div className="space-y-8">
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight">Dashboard Overview</h1>
                    <p className="text-sm text-muted-foreground">
                        Monitor AI performance, customer engagement, and active support operations.
                    </p>
                </div>
                <div className="flex items-center gap-3">
                    <Link href="/playground">
                        <Button size="sm" className="gap-2">
                            <Bot className="h-4 w-4" /> Test AI Agent
                        </Button>
                    </Link>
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
                            CardContent
                            <CardContent>
                                <div className="text-2xl font-bold">{stat.value}</div>
                                <p className="text-xs text-emerald-600 mt-1 flex items-center gap-1 font-medium">
                                    <TrendingUp className="h-3 w-3" /> {stat.change} from last month
                                </p>
                            </CardContent>
                        </Card>
                    );
                })}
            </div>

            {/* Recent Activity & Quick Actions */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <Card className="lg:col-span-2 shadow-xs">
                    <CardHeader>
                        <CardTitle className="text-lg">Recent AI Escalations</CardTitle>
                        <CardDescription>Customer conversations escalated to human agents recently.</CardDescription>
                    </CardHeader>
                    <CardContent>
                        <div className="space-y-4">
                            {[
                                { name: "Sarah Connor", issue: "API Rate Limit Exceeded", time: "10 mins ago", status: "Open" },
                                { name: "John Doe", issue: "Custom Webhook Auth Failure", time: "1 hour ago", status: "In Progress" },
                                { name: "Alex Smith", issue: "Billing Invoice Correction Q3", time: "3 hours ago", status: "Resolved" },
                            ].map((item, i) => (
                                <div key={i} className="flex items-center justify-between p-3 border rounded-lg bg-muted/20">
                                    <div className="space-y-0.5">
                                        <div className="text-sm font-semibold">{item.name}</div>
                                        <div className="text-xs text-muted-foreground">{item.issue}</div>
                                    </div>
                                    <div className="flex items-center gap-3">
                                        <Badge variant={item.status === "Resolved" ? "secondary" : "default"} className="text-xs">
                                            {item.status}
                                        </Badge>
                                        <span className="text-xs text-muted-foreground">{item.time}</span>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </CardContent>
                </Card>

                <Card className="shadow-xs">
                    <CardHeader>
                        <CardTitle className="text-lg">Quick Links</CardTitle>
                        <CardDescription>Manage workspace settings & RAG indices.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-3">
                        <Link href="/knowledge-base" className="flex items-center justify-between p-3 border rounded-lg hover:bg-muted/50 transition-colors">
                            <div className="flex items-center gap-3">
                                <FileText className="h-4 w-4 text-primary" />
                                <span className="text-sm font-medium">Upload Documents</span>
                            </div>
                            <ArrowUpRight className="h-4 w-4 text-muted-foreground" />
                        </Link>
                        <Link href="/tickets" className="flex items-center justify-between p-3 border rounded-lg hover:bg-muted/50 transition-colors">
                            <div className="flex items-center gap-3">
                                <LifeBuoy className="h-4 w-4 text-primary" />
                                <span className="text-sm font-medium">Review Tickets</span>
                            </div>
                            <ArrowUpRight className="h-4 w-4 text-muted-foreground" />
                        </Link>
                        <Link href="/analytics" className="flex items-center justify-between p-3 border rounded-lg hover:bg-muted/50 transition-colors">
                            <div className="flex items-center gap-3">
                                <TrendingUp className="h-4 w-4 text-primary" />
                                <span className="text-sm font-medium">View Analytics</span>
                            </div>
                            <ArrowUpRight className="h-4 w-4 text-muted-foreground" />
                        </Link>
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}