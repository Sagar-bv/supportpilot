"use client";

import React from "react";
import { Bot, Minimize2, X } from "lucide-react";
import { Button } from "@/components/ui/button";

interface WidgetHeaderProps {
    tenantId: string;
    onClose: () => void;
}

export function WidgetHeader({ tenantId, onClose }: WidgetHeaderProps) {
    return (
        <div className="bg-primary text-primary-foreground p-4 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
                <div className="h-8 w-8 rounded-full bg-primary-foreground/20 flex items-center justify-center">
                    <Bot className="h-4 w-4" />
                </div>
                <div>
                    <h3 className="text-xs font-bold capitalize tracking-tight">{tenantId} Support</h3>
                    <p className="text-[10px] text-primary-foreground/80 flex items-center gap-1 font-medium">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" /> AI Assistant Online
                    </p>
                </div>
            </div>
            <div className="flex items-center gap-1">
                <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 text-primary-foreground hover:bg-primary-foreground/20 rounded-md"
                >
                    <Minimize2 className="h-3.5 w-3.5" />
                </Button>
                <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 text-primary-foreground hover:bg-primary-foreground/20 rounded-md"
                    onClick={onClose}
                >
                    <X className="h-3.5 w-3.5" />
                </Button>
            </div>
        </div>
    );
}