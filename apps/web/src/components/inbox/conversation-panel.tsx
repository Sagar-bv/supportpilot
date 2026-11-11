"use client";

import React from "react";
import { Bot } from "lucide-react";
import { CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

interface ConversationPanelProps {
    customerName: string;
    customerEmail: string;
    onTakeover?: () => void;
    children: React.ReactNode;
}

export function ConversationPanel({
    customerName,
    customerEmail,
    onTakeover,
    children,
}: ConversationPanelProps) {
    return (
        <div className="border rounded-lg shadow-xs flex flex-col h-[700px] overflow-hidden bg-background">
            <CardHeader className="border-b py-3 px-4 flex flex-row items-center justify-between">
                <div className="flex items-center gap-3">
                    <div className="h-8 w-8 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-xs">
                        {customerName.split(" ").map((n) => n[0]).join("")}
                    </div>
                    <div>
                        <CardTitle className="text-sm font-bold">{customerName}</CardTitle>
                        <CardDescription className="text-[11px]">{customerEmail} • Active Session</CardDescription>
                    </div>
                </div>
                <Button size="sm" variant="outline" className="text-xs gap-1.5" onClick={onTakeover}>
                    <Bot className="h-3.5 w-3.5 text-primary" /> Takeover AI Thread
                </Button>
            </CardHeader>
            {children}
        </div>
    );
}