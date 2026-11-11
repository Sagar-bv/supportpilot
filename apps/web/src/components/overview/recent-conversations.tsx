"use client";

import React from "react";
import { MessageSquare, ArrowUpRight } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import Link from "next/link";

export interface ConversationItem {
    id: string;
    customer: string;
    preview: string;
    status: "Active" | "Resolved" | "Pending";
    time: string;
}

interface RecentConversationsProps {
    conversations: ConversationItem[];
}

export function RecentConversations({ conversations }: RecentConversationsProps) {
    return (
        <Card className="shadow-xs">
            <CardHeader className="flex flex-row items-center justify-between">
                <div>
                    <CardTitle className="text-lg">Recent Conversations</CardTitle>
                    <CardDescription>Live incoming customer chats across channels.</CardDescription>
                </div>
                <Link href="/inbox">
                    <Badge variant="outline" className="text-xs cursor-pointer hover:bg-muted gap-1">
                        View All <ArrowUpRight className="h-3 w-3" />
                    </Badge>
                </Link>
            </CardHeader>
            <CardContent className="space-y-3">
                {conversations.map((c) => (
                    <div key={c.id} className="flex items-center justify-between p-3 border rounded-lg hover:bg-muted/30 transition-colors">
                        <div className="space-y-0.5 overflow-hidden pr-4">
                            <div className="flex items-center gap-2">
                                <span className="text-xs font-bold text-foreground">{c.customer}</span>
                                <span className="text-[10px] text-muted-foreground">{c.time}</span>
                            </div>
                            <p className="text-xs text-muted-foreground truncate">{c.preview}</p>
                        </div>
                        <span
                            className={`text-[10px] font-medium px-2 py-0.5 rounded-full shrink-0 ${c.status === "Active"
                                    ? "bg-emerald-500/10 text-emerald-600"
                                    : c.status === "Pending"
                                        ? "bg-amber-500/10 text-amber-600"
                                        : "bg-muted text-muted-foreground"
                                }`}
                        >
                            {c.status}
                        </span>
                    </div>
                ))}
            </CardContent>
        </Card>
    );
}