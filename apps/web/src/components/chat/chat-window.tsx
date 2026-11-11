"use client";

import React, { useState, useRef, useEffect } from "react";
import { Send, Bot, User, FileText, AlertCircle, Loader2 } from "lucide-react";
import { Message, StreamEventPayload } from "../../types/conversation";
import { Button } from "../ui/button";
import { Input } from "../ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { Badge } from "../ui/badge";

export interface ChatWindowProps {
    conversationId: string;
    initialMessages?: Message[];
    onSendMessage?: (content: string) => void;
    isStreaming?: boolean;
    streamedMessages?: Message[];
}

/**
 * ChatWindow component for live customer support and AI agent interactions.
 * Displays message history, source citations, and real-time streaming tokens.
 */
export function ChatWindow({
    conversationId,
    initialMessages = [],
    onSendMessage,
    isStreaming = false,
}: ChatWindowProps) {
    const [messages, setMessages] = useState<Message[]>(initialMessages);
    const [inputContent, setInputContent] = useState("");
    const messagesEndRef = useRef<HTMLDivElement>(null);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages, isStreaming]);

    const handleSend = (e: React.FormEvent) => {
        e.preventDefault();
        if (!inputContent.trim()) return;

        const userMessage: Message = {
            id: `msg_${Date.now()}`,
            conversationId,
            senderType: "customer",
            content: inputContent,
            createdAt: new Date().toISOString(),
            status: "sent",
        };

        setMessages((prev) => [...prev, userMessage]);
        onSendMessage?.(inputContent);
        setInputContent("");
    };

    return (
        <Card className="flex flex-col h-[650px] w-full max-w-4xl mx-auto shadow-md">
            <CardHeader className="border-b bg-muted/40 py-4">
                <div className="flex items-center justify-between">
                    <CardTitle className="text-base font-semibold flex items-center gap-2">
                        <Bot className="h-5 w-5 text-primary" />
                        SupportPilot Live Session
                    </CardTitle>
                    <Badge variant="outline" className="text-xs">
                        ID: {conversationId}
                    </Badge>
                </div>
            </CardHeader>

            <CardContent className="flex-1 overflow-y-auto p-4 space-y-4">
                {messages.length === 0 ? (
                    <div className="flex flex-col items-center justify-center h-full text-muted-foreground space-y-2">
                        <Bot className="h-10 w-10 text-muted-foreground/60" />
                        <p className="text-sm">No messages yet. Start the conversation below!</p>
                    </div>
                ) : (
                    messages.map((msg) => (
                        <div
                            key={msg.id}
                            className={`flex items-start gap-3 ${msg.senderType === "customer" ? "flex-row-reverse" : "flex-row"
                                }`}
                        >
                            <div
                                className={`flex h-8 w-8 shrink-0 select-none items-center justify-center rounded-full text-white ${msg.senderType === "customer"
                                        ? "bg-primary"
                                        : msg.senderType === "ai"
                                            ? "bg-emerald-600"
                                            : "bg-blue-600"
                                    }`}
                            >
                                {msg.senderType === "customer" ? (
                                    <User className="h-4 w-4" />
                                ) : (
                                    <Bot className="h-4 w-4" />
                                )}
                            </div>

                            <div
                                className={`max-w-[75%] rounded-lg p-3 text-sm shadow-sm ${msg.senderType === "customer"
                                        ? "bg-primary text-primary-foreground"
                                        : "bg-muted text-foreground border"
                                    }`}
                            >
                                <div className="font-xs opacity-75 mb-1 text-[10px] uppercase tracking-wider">
                                    {msg.senderName || msg.senderType}
                                </div>
                                <div className="whitespace-pre-wrap leading-relaxed">{msg.content}</div>

                                {msg.citations && msg.citations.length > 0 && (
                                    <div className="mt-3 pt-2 border-t border-border/60 space-y-1.5">
                                        <div className="text-[11px] font-semibold flex items-center gap-1 opacity-80">
                                            <FileText className="h-3 w-3" /> Sources / Citations:
                                        </div>
                                        {msg.citations.map((cite) => (
                                            <div
                                                key={cite.id}
                                                className="text-xs bg-background/80 text-foreground rounded p-1.5 border shadow-2xs"
                                            >
                                                <div className="font-medium text-[11px] text-primary">
                                                    {cite.title}
                                                </div>
                                                <div className="text-[10px] text-muted-foreground truncate">
                                                    {cite.snippet}
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </div>
                        </div>
                    ))
                )}

                {isStreaming && (
                    <div className="flex items-center gap-2 text-muted-foreground text-xs py-2">
                        <Loader2 className="h-4 w-4 animate-spin text-primary" />
                        <span>AI is typing response...</span>
                    </div>
                )}

                <div ref={messagesEndRef} />
            </CardContent>

            <div className="p-4 border-t bg-background">
                <form onSubmit={handleSend} className="flex items-center gap-2">
                    <Input
                        value={inputContent}
                        onChange={(e) => setInputContent(e.target.value)}
                        placeholder="Type your message to SupportPilot AI..."
                        className="flex-1"
                        disabled={isStreaming}
                    />
                    <Button type="submit" disabled={isStreaming || !inputContent.trim()}>
                        <Send className="h-4 w-4" />
                    </Button>
                </form>
            </div>
        </Card>
    );
}