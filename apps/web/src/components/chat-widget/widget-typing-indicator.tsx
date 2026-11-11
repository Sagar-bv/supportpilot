"use client";

import React from "react";
import { Bot } from "lucide-react";

export function WidgetTypingIndicator() {
    return (
        <div className="flex items-start gap-2.5 max-w-[85%] mr-auto">
            <div className="h-7 w-7 rounded-full bg-muted border text-muted-foreground flex items-center justify-center shrink-0">
                <Bot className="h-3.5 w-3.5" />
            </div>
            <div className="bg-muted border rounded-2xl rounded-bl-xs p-3 shadow-xs flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce [animation-delay:-0.3s]" />
                <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce [animation-delay:-0.15s]" />
                <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground animate-bounce" />
            </div>
        </div>
    );
}