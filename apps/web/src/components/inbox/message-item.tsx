"use client";

import React from "react";

interface MessageItemProps {
    sender: "customer" | "ai" | "agent";
    name: string;
    text: string;
    time: string;
}

export function MessageItem({ sender, name, text, time }: MessageItemProps) {
    const isCustomer = sender === "customer";

    return (
        <div className={`flex flex-col max-w-[80%] ${isCustomer ? "mr-auto items-start" : "ml-auto items-end"}`}>
            <div className="flex items-center gap-2 mb-1 px-1">
                <span className="text-[11px] font-semibold text-muted-foreground">{name}</span>
                <span className="text-[9px] text-muted-foreground">{time}</span>
            </div>
            <div
                className={`p-3 rounded-2xl text-xs leading-relaxed ${isCustomer
                        ? "bg-background border text-foreground rounded-bl-xs shadow-xs"
                        : "bg-primary text-primary-foreground rounded-br-xs"
                    }`}
            >
                {text}
            </div>
        </div>
    );
}