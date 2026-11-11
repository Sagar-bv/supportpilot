"use client";

import React from "react";
import { Bot, User } from "lucide-react";

interface WidgetMessageProps {
    sender: "user" | "ai";
    text: string;
    time: string;
}

export function WidgetMessage({ sender, text, time }: WidgetMessageProps) {
    const isUser = sender === "user";

    return (
        <div className={`flex items-start gap-2.5 max-w-[85%] ${isUser ? "ml-auto flex-row-reverse" : "mr-auto"}`}>
            <div className={`h-7 w-7 rounded-full flex items-center justify-center shrink-0 ${isUser ? "bg-primary text-primary-foreground" : "bg-muted border text-muted-foreground"}`}>
                {isUser ? <User className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}
            </div>
            <div className="space-y-1">
                <div
                    className={`p-3 rounded-2xl text-xs leading-relaxed ${isUser
                            ? "bg-primary text-primary-foreground rounded-br-xs"
                            : "bg-muted border text-foreground rounded-bl-xs shadow-xs"
                        }`}
                >
                    {text}
                </div>
                <div className={`text-[9px] text-muted-foreground px-1 ${isUser ? "text-right" : "text-left"}`}>
                    {time}
                </div>
            </div>
        </div>
    );
}