"use client";

import React, { useState } from "react";
import { MessageSquare, Search, Filter, Bot, User, CheckCircle2, Clock, Send, Paperclip } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

export default function InboxPage() {
    const [selectedConversation, setSelectedConversation] = useState("conv_1");
    const [replyText, setReplyText] = useState("");

    const conversations = [
        {
            id: "conv_1",
            customer: "Sarah Connor",
            email: "sarah@cyberdyne.io",
            lastMessage: "I need help configuring my API webhook endpoints.",
            time: "5m ago",
            status: "Active",
            agent: "AI Autonomous",
            unread: true,
        },
        {
            id: "conv_2",
            customer: "John Doe",
            email: "john@acme.com",
            lastMessage: "Thanks for resolving the billing issue so quickly!",
            time: "1h ago",
            status: "Resolved",
            agent: "Alex Morgan",
            unread: false,
        },
        {
            id: "conv_3",
            customer: "Jane Smith",
            email: "jane@globex.org",
            lastMessage: "How do I upgrade my tenant plan for custom domain support?",
            time: "3h ago",
            status: "Pending",
            agent: "AI Autonomous",
            unread: false,
        },
    ];

    const messages = [
        {
            id: "m_1",
            sender: "customer",
            name: "Sarah Connor",
            text: "Hello, I need help configuring my API webhook endpoints for real-time ticket updates.",
            time: "10:14 AM",
        },
        {
            id: "m_2",
            sender: "ai",
            name: "SupportPilot Agent",
            text: "Hi Sarah! I can certainly help with that. You can configure webhook endpoints under Workspace Settings > Webhooks by providing your HTTPS target URL and selecting event triggers.",
            time: "10:15 AM",
        },
        {
            id: "m_3",
            sender: "customer",
            name: "Sarah Connor",
            text: "Got it. Is there a way to verify the signature header to ensure requests are authentic?",
            time: "10:18 AM",
        },
    ];

    const handleSendReply = (e: React.FormEvent) => {
        e.preventDefault();
        if (!replyText.trim()) return;
        setReplyText("");
    };

    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-bold tracking-tight">Customer Inbox</h1>
                <p className="text-sm text-muted-foreground">
                    Monitor live chat streams, take over AI autonomous threads, and reply to customer inquiries.
                </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 h-[700px]">
                {/* Conversation List */}
                <Card className="lg:col-span-1 shadow-xs flex flex-col overflow-hidden">
                    <CardHeader className="border-b py-3 px-4">
                        <div className="relative">
                            <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
                            <Input placeholder="Search conversations..." className="pl-8 text-xs h-9 bg-muted/30" />
                        </div>
                    </CardHeader>
                    <CardContent className="p-0 flex-1 overflow-y-auto divide-y">
                        {conversations.map((c) => (
                            <div
                                key={c.id}
                                onClick={() => setSelectedConversation(c.id)}
                                className={`p-4 cursor-pointer transition-colors hover:bg-muted/50 ${selectedConversation === c.id ? "bg-muted/70 border-l-4 border-primary" : ""
                                    }`}
                            >
                                <div className="flex items-center justify-between mb-1">
                                    <span className="text-xs font-bold text-foreground">{c.customer}</span>
                                    <span className="text-[10px] text-muted-foreground">{c.time}</span>
                                </div>
                                <p className="text-xs text-muted-foreground truncate mb-2">{c.lastMessage}</p>
                                <div className="flex items-center justify-between">
                                    <Badge variant="outline" className="text-[10px] py-0 px-1.5 font-normal">
                                        {c.agent}
                                    </Badge>
                                    <span
                                        className={`text-[10px] font-medium px-1.5 py-0.5 rounded-full ${c.status === "Active"
                                                ? "bg-emerald-500/10 text-emerald-600"
                                                : c.status === "Pending"
                                                    ? "bg-amber-500/10 text-amber-600"
                                                    : "bg-muted text-muted-foreground"
                                            }`}
                                    >
                                        {c.status}
                                    </span>
                                </div>
                            </div>
                        ))}
                    </CardContent>
                </Card>

                {/* Active Chat Stream & Thread */}
                <Card className="lg:col-span-2 shadow-xs flex flex-col overflow-hidden">
                    <CardHeader className="border-b py-3 px-4 flex flex-row items-center justify-between">
                        <div className="flex items-center gap-3">
                            <div className="h-8 w-8 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-xs">
                                SC
                            </div>
                            <div>
                                <CardTitle className="text-sm font-bold">Sarah Connor</CardTitle>
                                <CardDescription className="text-[11px]">sarah@cyberdyne.io • Active Session</CardDescription>
                            </div>
                        </div>
                        <Button size="sm" variant="outline" className="text-xs gap-1.5">
                            <Bot className="h-3.5 w-3.5 text-primary" /> Takeover AI Thread
                        </Button>
                    </CardHeader>

                    {/* Messages Viewer */}
                    <CardContent className="flex-1 p-4 overflow-y-auto space-y-4 bg-muted/10">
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
                    </CardContent>

                    {/* Reply Form */}
                    <div className="p-3 border-t bg-background">
                        <form onSubmit={handleSendReply} className="flex items-center gap-2">
                            <Button type="button" variant="ghost" size="icon" className="h-9 w-9 text-muted-foreground shrink-0">
                                <Paperclip className="h-4 w-4" />
                            </Button>
                            <Input
                                placeholder="Type your reply as human agent..."
                                value={replyText}
                                onChange={(e) => setReplyText(e.target.value)}
                                className="text-xs h-9 flex-1"
                            />
                            <Button type="submit" size="sm" className="h-9 gap-1.5 px-4">
                                <Send className="h-3.5 w-3.5" /> Send
                            </Button>
                        </form>
                    </div>
                </Card>
            </div>
        </div>
    );
}