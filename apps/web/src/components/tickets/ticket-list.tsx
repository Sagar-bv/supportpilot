
"use client";

import React, { useState } from "react";
import {
    Search,
    MessageSquare,
    Clock,
    User,
    ChevronRight,
} from "lucide-react";

import type { Ticket, TicketStatus, TicketPriority } from "../../types/ticket";
import { Input } from "../ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "../ui/card";
import { Badge } from "../ui/badge";
import { Tabs, TabsList, TabsTrigger } from "../ui/tabs";

export interface TicketListProps {
    tickets?: Ticket[];
    onSelectTicket?: (ticketId: string) => void;
}

export function TicketList({
    tickets = [],
    onSelectTicket,
}: TicketListProps) {
    const [searchQuery, setSearchQuery] = useState("");
    const [activeTab, setActiveTab] = useState<string>("all");

    const filteredTickets = tickets.filter((ticket) => {
        const query = searchQuery.toLowerCase();

        const matchesSearch =
            ticket.subject.toLowerCase().includes(query) ||
            ticket.customerName.toLowerCase().includes(query) ||
            ticket.customerEmail.toLowerCase().includes(query) ||
            ticket.id.toLowerCase().includes(query);

        if (activeTab === "all") return matchesSearch;

        return matchesSearch && ticket.status === activeTab;
    });

    const getPriorityBadge = (priority: TicketPriority) => {
        switch (priority) {
            case "urgent":
                return <Badge variant="destructive">Urgent</Badge>;
            case "high":
                return <Badge className="bg-amber-600 text-white">High</Badge>;
            case "medium":
                return <Badge variant="secondary">Medium</Badge>;
            case "low":
                return <Badge variant="outline">Low</Badge>;
        }
    };

    const getStatusBadge = (status: TicketStatus) => {
        switch (status) {
            case "open":
                return <Badge className="bg-blue-600 text-white">Open</Badge>;
            case "in_progress":
                return <Badge className="bg-purple-600 text-white">In Progress</Badge>;
            case "pending":
                return <Badge variant="secondary">Pending</Badge>;
            case "resolved":
                return <Badge className="bg-emerald-600 text-white">Resolved</Badge>;
            case "closed":
                return <Badge variant="outline">Closed</Badge>;
        }
    };

    return (
        <Card className="w-full max-w-5xl mx-auto shadow-sm">
            <CardHeader className="border-b bg-muted/30">
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                    <div>
                        <CardTitle className="text-xl">Support Tickets</CardTitle>
                        <p className="text-sm text-muted-foreground">
                            Monitor, triage, and manage customer inquiries and escalated AI chats.
                        </p>
                    </div>

                    <div className="flex items-center gap-2 w-full sm:w-auto">
                        <div className="relative flex-1 sm:w-64">
                            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                            <Input
                                placeholder="Search tickets..."
                                value={searchQuery}
                                onChange={(event) => setSearchQuery(event.target.value)}
                                className="pl-9"
                            />
                        </div>
                    </div>
                </div>
            </CardHeader>

            <CardContent className="p-6">
                <Tabs
                    value={activeTab}
                    onValueChange={setActiveTab}
                    className="space-y-4"
                >
                    <TabsList>
                        <TabsTrigger value="all">
                            All Tickets ({tickets.length})
                        </TabsTrigger>
                        <TabsTrigger value="open">Open</TabsTrigger>
                        <TabsTrigger value="in_progress">In Progress</TabsTrigger>
                        <TabsTrigger value="pending">Pending</TabsTrigger>
                        <TabsTrigger value="resolved">Resolved</TabsTrigger>
                    </TabsList>

                    <div className="border rounded-lg divide-y bg-background">
                        {filteredTickets.length === 0 ? (
                            <div className="p-8 text-center text-muted-foreground">
                                <MessageSquare className="h-8 w-8 mx-auto mb-2 opacity-40" />
                                <p className="text-sm">
                                    No tickets found matching your filters.
                                </p>
                            </div>
                        ) : (
                            filteredTickets.map((ticket) => (
                                <div
                                    key={ticket.id}
                                    onClick={() => onSelectTicket?.(ticket.id)}
                                    className="flex items-center justify-between gap-4 p-4 hover:bg-muted/50 cursor-pointer transition-colors"
                                >
                                    <div className="space-y-1 min-w-0 max-w-[70%]">
                                        <div className="flex items-center gap-2">
                                            <span className="font-semibold text-sm text-primary">
                                                {ticket.id}
                                            </span>
                                            <h4 className="font-medium text-sm text-foreground truncate">
                                                {ticket.subject}
                                            </h4>
                                        </div>

                                        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                                            <span className="flex items-center gap-1">
                                                <User className="h-3.5 w-3.5" />
                                                {ticket.customerName}
                                            </span>

                                            {ticket.customerEmail && (
                                                <span>{ticket.customerEmail}</span>
                                            )}

                                            <span className="flex items-center gap-1">
                                                <Clock className="h-3.5 w-3.5" />
                                                {new Date(ticket.createdAt).toLocaleDateString()}
                                            </span>
                                        </div>
                                    </div>

                                    <div className="flex items-center gap-3 shrink-0">
                                        {getPriorityBadge(ticket.priority)}
                                        {getStatusBadge(ticket.status)}
                                        <ChevronRight className="h-4 w-4 text-muted-foreground" />
                                    </div>
                                </div>
                            ))
                        )}
                    </div>
                </Tabs>
            </CardContent>
        </Card>
    );
}
