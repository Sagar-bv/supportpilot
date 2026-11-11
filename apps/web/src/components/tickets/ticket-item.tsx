"use client";

import React from "react";
import { Ticket } from "lucide-react";
import { Badge } from "@/components/ui/badge";

interface TicketItemProps {
    id: string;
    subject: string;
    customer: string;
    priority: "high" | "medium" | "low";
    status: "open" | "in_progress" | "resolved";
    updatedAt: string;
    onClick: () => void;
    isSelected?: boolean;
}

export function TicketItem({
    id,
    subject,
    customer,
    priority,
    status,
    updatedAt,
    onClick,
    isSelected,
}: TicketItemProps) {
    return (
        <div
            onClick={onClick}
            className={`p-4 cursor-pointer transition-colors border-b last:border-0 hover:bg-muted/50 ${isSelected ? "bg-muted/70 border-l-4 border-primary" : ""
                }`}
        >
            <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-bold text-foreground flex items-center gap-1.5">
                    <Ticket className="h-3.5 w-3.5 text-primary" /> {id}
                </span>
                <span className="text-[10px] text-muted-foreground">{updatedAt}</span>
            </div>
            <h4 className="text-xs font-semibold text-foreground truncate mb-2">{subject}</h4>
            <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                <span>{customer}</span>
                <div className="flex items-center gap-2">
                    <Badge
                        variant="outline"
                        className={`text-[9px] py-0 px-1.5 uppercase ${priority === "high"
                                ? "border-destructive/30 text-destructive bg-destructive/10"
                                : "border-muted-foreground/30"
                            }`}
                    >
                        {priority}
                    </Badge>
                    <Badge
                        variant="outline"
                        className={`text-[9px] py-0 px-1.5 ${status === "open"
                                ? "border-amber-500/30 text-amber-600 bg-amber-500/10"
                                : "border-emerald-500/30 text-emerald-600 bg-emerald-500/10"
                            }`}
                    >
                        {status}
                    </Badge>
                </div>
            </div>
        </div>
    );
}