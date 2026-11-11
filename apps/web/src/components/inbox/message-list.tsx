"use client";

import React from "react";

export interface MessageItemData {
    id: string;
    sender: "customer" | "ai" | "agent";
    name: string;
    text: string;
    time: string;
}

interface MessageListProps {
    messages: MessageItemData[];
}

export function MessageList({ messages }: MessageListProps) {
    return (
        <div className="flex-1 p-4 overflow-y-auto space-y-4 bg-muted/10">
            {messages.map((m) => (
                <div
                    key={m.id}
                    className={`flex flex-col max-w-[80%] ${m.sender === "customer" ? "mr-auto items-start" : "ml-auto items-end"
                        }`}
                >
                    <div className="flex items-center gap-2 mb-1 px-1">
                        <span className="text-[11px] font-semibold text-muted-foreground">{m.name}</span>
                        <span className="text-[9px] text-muted-foreground">{m.time}</span>
                    </div>
                    <div
                        className={`p-3 rounded-2xl text-xs leading-relaxed ${m.sender === "customer"
                                ? "bg-background border text-foreground rounded-bl-xs shadow-xs"
                                : "bg-primary text-primary-foreground rounded-br-xs"
                            }`}
                    >
                        {m.text}
                    </div>
                </div>
            ))}
        </div>
    );
}