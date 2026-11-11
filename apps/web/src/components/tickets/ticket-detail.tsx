"use client";

import React, { useState } from "react";
import { Ticket, User, Bot, Send, ShieldCheck, Clock, Paperclip } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

interface TicketDetailProps {
    ticketId: string;
    subject: string;
    customer: string;
    email: string;
    status: string;
    priority: string;
    onTakeover?: () => void;
}

export function TicketDetail({
    ticketId,
    subject,
    customer,
    email,
    status,
    priority,
    onTakeover,
}: TicketDetailProps) {
    const [reply, setReply] = useState("");
    const [messages, setMessages] = useState([
        {
            id: "m1",
            sender: "customer",
            name: customer,
            text: "Hello team, my webhook endpoint is returning 500 errors when receiving notification events.",
            time: "10:14 AM",
        },
        {
            id: "m2",
            sender: "ai",
            name: "SupportPilot Agent",
            text: "Hi! I checked your tenant telemetry. Ensure your endpoint responds with a 2xx status within 3 seconds to prevent gateway timeouts.",
            time: "10:15 AM",
        },
    ]);

    const handleSend = (e: React.FormEvent) => {
        e.preventDefault();
        if (!reply.trim()) return;
        setMessages((prev) => [
            ...prev,
            {
                id: Date.now().toString(),
                sender: "agent",
                name: "Human Agent",
                text: reply,
                time: "Just now",
            },
        ]);
        setReply("");
    };

    return (
        <Card className="shadow-xs h-full flex flex-col overflow-hidden">
            <CardHeader className="border-b py-3 px-4 flex flex-row items-center justify-between">
                <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                        <span className="text-xs font-mono font-bold text-primary">{ticketId}</span>
                        <Badge variant="outline" className="text-[10px]">{status}</Badge>
                        <Badge variant="outline" className="text-[10px] uppercase text-destructive">{priority}</Badge>
                    </div>
                    <CardTitle className="text-sm font-bold">{subject}</CardTitle>
                    <CardDescription className="text-[11px]">{customer} ({email})</CardDescription>
                </div>
                <Button size="sm" variant="outline" className="text-xs gap-1.5" onClick={onTakeover}>
                    <Bot className="h-3.5 w-3.5 text-primary" /> Takeover AI Thread
                </Button>
            </CardHeader>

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
                                    : m.sender === "ai"
                                        ? "bg-primary/90 text-primary-foreground rounded-br-xs"
                                        : "bg-primary text-primary-foreground rounded-br-xs"
                                }`}
                        >
                            {m.text}
                        </div>
                    </div>
                ))}
            </CardContent>

            <div className="p-3 border-t bg-background">
                <form onSubmit={handleSend} className="flex items-center gap-2">
                    <Button type="button" variant="ghost" size="icon" className="h-9 w-9 text-muted-foreground shrink-0">
                        <Paperclip className="h-4 w-4" />
                    </Button>
                    <Input
                        placeholder="Type reply..."
                        value={reply}
                        onChange={(e) => setReply(e.target.value)}
                        className="text-xs h-9 flex-1"
                    />
                    <Button type="submit" size="sm" className="h-9 gap-1 px-3">
                        <Send className="h-3.5 w-3.5" /> Send
                    </Button>
                </form>
            </div>
        </Card>
    );
}