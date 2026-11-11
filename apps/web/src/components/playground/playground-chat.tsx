"use client";

import React, { useState } from "react";
import { Send, Bot, User, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface Message {
    id: string;
    sender: "user" | "ai";
    text: string;
}

interface PlaygroundChatProps {
    onSendMessage?: (text: string) => void;
}

export function PlaygroundChat({ onSendMessage }: PlaygroundChatProps) {
    const [messages, setMessages] = useState<Message[]>([
        {
            id: "1",
            sender: "ai",
            text: "Hello! I am your RAG-powered AI support assistant. Ask me anything about your indexed documents.",
        },
    ]);
    const [input, setInput] = useState("");

    const handleSend = (e: React.FormEvent) => {
        e.preventDefault();
        if (!input.trim()) return;

        const userMsg: Message = { id: Date.now().toString(), sender: "user", text: input };
        setMessages((prev) => [...prev, userMsg]);
        setInput("");

        if (onSendMessage) onSendMessage(input);

        setTimeout(() => {
            const aiMsg: Message = {
                id: (Date.now() + 1).toString(),
                sender: "ai",
                text: "Based on your tenant's vector embeddings, here is the answer retrieved from the knowledge base documents.",
            };
            setMessages((prev) => [...prev, aiMsg]);
        }, 1000);
    };

    return (
        <div className="flex flex-col h-[600px] border rounded-lg bg-background overflow-hidden shadow-xs">
            <div className="bg-muted/40 p-4 border-b flex items-center justify-between">
                <div className="flex items-center gap-2">
                    <Bot className="h-4 w-4 text-primary" />
                    <span className="text-xs font-semibold">Playground Sandbox Session</span>
                </div>
                <span className="text-[10px] text-emerald-600 font-medium bg-emerald-500/10 px-2 py-0.5 rounded-full">
                    Model: GPT-4o + RAG
                </span>
            </div>

            <div className="flex-1 p-4 overflow-y-auto space-y-4 bg-muted/10">
                {messages.map((m) => (
                    <div key={m.id} className={`flex items-start gap-3 max-w-[85%] ${m.sender === "user" ? "ml-auto flex-row-reverse" : ""}`}>
                        <div className={`h-7 w-7 rounded-full flex items-center justify-center shrink-0 ${m.sender === "user" ? "bg-primary text-primary-foreground" : "bg-muted border text-muted-foreground"}`}>
                            {m.sender === "user" ? <User className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}
                        </div>
                        <div className={`p-3 rounded-xl text-xs leading-relaxed ${m.sender === "user" ? "bg-primary text-primary-foreground" : "bg-background border shadow-xs text-foreground"}`}>
                            {m.text}
                        </div>
                    </div>
                ))}
            </div>

            <form onSubmit={handleSend} className="p-3 border-t bg-background flex items-center gap-2">
                <Input
                    placeholder="Test prompt against RAG index..."
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    className="text-xs h-9"
                />
                <Button type="submit" size="sm" className="h-9 px-4 gap-1.5">
                    <Send className="h-3.5 w-3.5" /> Send
                </Button>
            </form>
        </div>
    );
}