"use client";

import React from "react";
import { Activity, ShieldCheck, Bot, FileText, UserPlus } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export interface ActivityItem {
    id: string;
    type: "rag_sync" | "ticket_resolved" | "agent_takeover" | "user_joined";
    description: string;
    time: string;
}

interface RecentActivityProps {
    activities: ActivityItem[];
}

export function RecentActivity({ activities }: RecentActivityProps) {
    return (
        <Card className="shadow-xs">
            <CardHeader>
                <CardTitle className="text-lg">Recent Workspace Activity</CardTitle>
                <CardDescription>Real-time audit log of multi-tenant RAG and support events.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
                {activities.map((act) => (
                    <div key={act.id} className="flex items-start gap-3 pb-3 border-b last:border-0 last:pb-0">
                        <div className="h-8 w-8 rounded-full bg-muted flex items-center justify-center shrink-0 text-muted-foreground mt-0.5">
                            {act.type === "rag_sync" && <FileText className="h-4 w-4 text-primary" />}
                            {act.type === "ticket_resolved" && <ShieldCheck className="h-4 w-4 text-emerald-600" />}
                            {act.type === "agent_takeover" && <Bot className="h-4 w-4 text-amber-600" />}
                            {act.type === "user_joined" && <UserPlus className="h-4 w-4 text-blue-600" />}
                        </div>
                        <div className="flex-1 space-y-0.5">
                            <p className="text-xs font-medium text-foreground">{act.description}</p>
                            <span className="text-[10px] text-muted-foreground">{act.time}</span>
                        </div>
                    </div>
                ))}
            </CardContent>
        </Card>
    );
}