"use client";

import React, { useState } from "react";
import { MessageSquare, Search, User, Clock, CheckCircle2, ChevronRight, Bot } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { ChatWindow } from "@/components/chat/chat-window";

export default function InboxPage() {
    const [selectedConversation, setSelectedConversation] = useState<string | null>("conv_1");

    const conversations = [
        {
            id: "conv_1",
            customerName: "Sarah Connor",
            customerEmail: "sarah.connor@example.com",
            lastMessage: "Enterprise rate limits allow up to 10,000 requests...",
            time: "2 mins ago",
            status: "Active",
            unread: true,
        },
        {
            id: "conv_2",
            customerName: "John Doe",
            customerEmail: "john.doe@example.com",
            lastMessage: "How to configure custom webhook authentication?",
            time: "45 mins ago",
            status: "Waiting on Agent",
            unread: false,
        },
        {
            id: "conv_3",
            customerName: "Alex Smith",
            customerEmail: "alex.smith@example.com",
            lastMessage: "Thanks for resolving the billing invoice issue!",
            time: "3 hours ago",
            status: "Resolved",
            unread: false,
        },
    ];

    const mockMessages = [
        {
            id: "msg_1",
            conversationId: "conv_1",
            senderType: "customer" as const,
            senderName: "Sarah Connor",
            content: "Hello! We are experiencing intermittent 429 errors when making bulk API calls.",
            createdAt: new Date(Date.now() - 60000).toISOString(),
            status: "delivered" as const,
        },
        {
            id: "msg_2",
            conversationId: "conv_1",
            senderType: "ai" as const,
            senderName: "SupportPilot AI",
            content: "Hello Sarah! I can help you with that. Enterprise tier rate limits allow up to 10,000 requests per minute.",
            createdAt: new Date(Date.now() - 30000).toISOString(),
            status: "delivered" as const,
            citations: [
                {
                    id: "cite_1",
                    documentId: "doc_99",
                    title: "Enterprise Rate Limits & Throttling Policy v2",
                    snippet: "Enterprise customers receive 10,000 req/min baseline with burst allowance up to 15,000 req/min.",
                    score: 0.94,
                },
            ],
        },
    ];

    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-bold tracking-tight">Support Inbox</h1>
                <p className="text-sm text-muted-foreground">
                    Real-time customer conversations managed by AI and human support agents.
                </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 h-[700px]">
                {/* Conversation List */}
                <Card className="flex flex-col h-full shadow-xs">
                    <CardHeader className="border-b py-4">
                        <CardTitle className="text-base">Conversations</CardTitle>
                        <div className="relative mt-2">
                            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                            <Input placeholder="Search messages..." className="pl-9 text-xs" />
                        </div>
                    </CardHeader>
                    <CardContent className="flex-1 overflow-y-auto p-0 divide-y">
                        {conversations.map((conv) => (
                            <div
                                key={conv.id}
                                onClick={() => setSelectedConversation(conv.id)}
                                className={`p-4 cursor-pointer transition-colors flex items-start justify-between ${selectedConversation === conv.id ? "bg-muted/60" : "hover:bg-muted/30"
                                    }`}
                            >
                                <div className="space-y-1 max-w-[80%]">
                                    <div className="flex items-center gap-2">
                                        <span className="font-semibold text-sm">{conv.customerName}</span>
                                        {conv.unread && <span className="h-2 w-2 rounded-full bg-primary" />}
                                    </div>
                                    <p className="text-xs text-muted-foreground truncate">{conv.lastMessage}</p>
                                </div>
                                <div className="text-[10px] text-muted-foreground">{conv.time}</div>
                            </div>
                        ))}
                    </CardContent>
                </Card>

                {/* Chat Window View */}
                <div className="lg:col-span-2 flex flex-col h-full">
                    {selectedConversation ? (
                        <ChatWindow conversationId={selectedConversation} initialMessages={mockMessages} />
                    ) : (
                        <Card className="flex flex-col items-center justify-center h-full text-muted-foreground">
                            <MessageSquare className="h-10 w-10 mb-2 opacity-40" />
                            <p className="text-sm">Select a conversation from the inbox to start messaging.</p>
                        </Card>
                    )}
                </div>
            </div>
        </div>
    );
}