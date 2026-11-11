"use client";

import React from "react";
import { Badge } from "@/components/ui/badge";

interface ConversationItemProps {
    customer: string;
    preview: string;
    time: string;
    status: "Active" | "Resolved" | "Pending";
    agent: string;
    isSelected?: boolean;
    onClick: () => void;
}

export function ConversationItem({
    customer,
    preview,
    time,
    status,
    agent,
    isSelected,
    onClick,
}: ConversationItemProps) {
    return (
        <div
            onClick={onClick}
            className={`p-4 cursor-pointer transition-colors hover:bg-muted/50 ${isSelected ? "bg-muted/70 border-l-4 border-primary" : ""
                }`}
        >
            <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-bold text-foreground">{customer}</span>
                <span className="text-[10px] text-muted-foreground">{time}</span>
            </div>
            <p className="text-xs text-muted-foreground truncate mb-2">{preview}</p>
            <div className="flex items-center justify-between">
                <Badge variant="outline" className="text-[10px] py-0 px-1.5 font-normal">
                    {agent}
                </Badge>
                <span
                    className={`text-[10px] font-medium px-1.5 py-0.5 rounded-full ${status === "Active"
                            ? "bg-emerald-500/10 text-emerald-600"
                            : status === "Pending"
                                ? "bg-amber-500/10 text-amber-600"
                                : "bg-muted text-muted-foreground"
                        }`}
                >
                    {status}
                </span>
            </div>
        </div>
    );
}