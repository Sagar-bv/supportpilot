"use client";

import React, { useState } from "react";
import { WidgetHeader } from "./widget-header";
import { WidgetMessageList } from "./widget-message-list";
import { WidgetMessageInput } from "./widget-message-input";
import { MessageCircle } from "lucide-react";
import { Button } from "@/components/ui/button";

export interface ChatMessage {
    id: string;
    sender: "user" | "ai";
    text: string;
    time: string;
}

interface ChatWidgetProps {
    tenantId?: string;
    defaultOpen?: boolean;
}

export function ChatWidget({ tenantId = "acme-corp", defaultOpen = true }: ChatWidgetProps) {
    const [isOpen, setIsOpen] = useState(defaultOpen);
    const [messages, setMessages] = useState<ChatMessage[]>([
        {
            id: "cw_1",
            sender: "ai",
            text: `Hello! Welcome to ${tenantId} support. How can I assist you today?`,
            time: "Just now",
        },
    ]);

    const handleSendMessage = (text: string) => {
        const userMsg: ChatMessage = {
            id: `cw_${Date.now()}`,
            sender: "user",
            text,
            time: "Just now",
        };

        setMessages((prev) => [...prev, userMsg]);

        // Simulate RAG AI response
        setTimeout(() => {
            const aiMsg: ChatMessage = {
                id: `cw_${Date.now() + 1}`,
                sender: "ai",
                text: "I've processed your query against our knowledge base. Let me know if you'd like to escalate this to a human agent.",
                time: "Just now",
            };
            setMessages((prev) => [...prev, aiMsg]);
        }, 1000);
    };

    if (!isOpen) {
        return (
            <div className="fixed bottom-6 right-6 z-50">
                <Button
                    onClick={() => setIsOpen(true)}
                    size="icon"
                    className="h-14 w-14 rounded-full shadow-2xl bg-primary text-primary-foreground hover:scale-105 transition-transform"
                >
                    <MessageCircle className="h-6 w-6" />
                </Button>
            </div>
        );
    }

    return (
        <div className="fixed bottom-6 right-6 z-50 w-full max-w-sm flex flex-col h-[580px] shadow-2xl rounded-2xl border bg-background overflow-hidden animate-in fade-in slide-in-from-bottom-4">
            <WidgetHeader tenantId={tenantId} onClose={() => setIsOpen(false)} />
            <WidgetMessageList messages={messages} />
            <WidgetMessageInput onSend={handleSendMessage} />
        </div>
    );
}