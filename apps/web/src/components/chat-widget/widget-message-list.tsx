"use client";

import React from "react";
import { WidgetMessage } from "./widget-message";
import { ChatMessage } from "./chat-widget";

interface WidgetMessageListProps {
    messages: ChatMessage[];
}

export function WidgetMessageList({ messages }: WidgetMessageListProps) {
    return (
        <div className="flex-1 p-4 overflow-y-auto space-y-3 bg-muted/10">
            {messages.map((m) => (
                <WidgetMessage key={m.id} sender={m.sender} text={m.text} time={m.time} />
            ))}
        </div>
    );
}