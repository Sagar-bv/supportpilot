
"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
    MessageSquare,
    Search,
    RefreshCw,
} from "lucide-react";

import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ChatWindow } from "@/components/chat/chat-window";
import { apiClient, ApiError } from "@/lib/api-client";
import { getStoredUser } from "@/lib/session";
import type { Message } from "@/types/conversation";

interface ApiTicket {
    id: number;
    tenant_id: number;
    customer_id: number;
    assignee_id: number | null;
    subject: string;
    description: string;
    status: "open" | "in_progress" | "pending" | "resolved" | "closed";
    priority: "low" | "medium" | "high" | "urgent";
    created_at: string;
    updated_at: string;
}

interface ApiCustomer {
    id: number;
    tenant_id: number;
    name: string;
    email: string;
    created_at: string;
}

interface ApiTicketMessage {
    id: number;
    ticket_id: number;
    sender_type: "customer" | "agent";
    sender_id: number | null;
    body: string;
    created_at: string;
}

interface InboxConversation {
    ticket: ApiTicket;
    customer: ApiCustomer | undefined;
    lastMessage: string;
    lastMessageAt: string;
}

function formatRelativeTime(value: string): string {
    const date = new Date(value);
    const difference = Date.now() - date.getTime();

    if (Number.isNaN(date.getTime())) return "";

    const minutes = Math.floor(difference / 60000);

    if (minutes < 1) return "Just now";
    if (minutes < 60) return `${minutes} mins ago`;

    const hours = Math.floor(minutes / 60);

    if (hours < 24) return `${hours} hours ago`;

    const days = Math.floor(hours / 24);

    if (days < 7) return `${days} days ago`;

    return date.toLocaleDateString();
}

function statusLabel(status: ApiTicket["status"]): string {
    const labels: Record<ApiTicket["status"], string> = {
        open: "Open",
        in_progress: "In Progress",
        pending: "Pending",
        resolved: "Resolved",
        closed: "Closed",
    };

    return labels[status];
}

function statusVariant(
    status: ApiTicket["status"]
): "default" | "secondary" | "outline" {
    if (status === "open" || status === "in_progress") {
        return "default";
    }

    if (status === "resolved" || status === "closed") {
        return "secondary";
    }

    return "outline";
}

export default function InboxPage() {
    const currentUser = getStoredUser();

    const [conversations, setConversations] = useState<InboxConversation[]>([]);
    const [selectedTicketId, setSelectedTicketId] = useState<number | null>(null);
    const [messages, setMessages] = useState<Message[]>([]);
    const [search, setSearch] = useState("");

    const [loading, setLoading] = useState(true);
    const [messagesLoading, setMessagesLoading] = useState(false);
    const [error, setError] = useState("");
    const [messageError, setMessageError] = useState("");

    const selectedConversation = conversations.find(
        (conversation) => conversation.ticket.id === selectedTicketId
    );

    const loadConversations = useCallback(async (signal?: AbortSignal) => {
        try {
            setLoading(true);
            setError("");

            const [tickets, customers] = await Promise.all([
                apiClient<ApiTicket[]>("/api/v1/tickets", {
                    signal,
                    cache: "no-store",
                }),
                apiClient<ApiCustomer[]>("/api/v1/customers", {
                    signal,
                    cache: "no-store",
                }),
            ]);

            const customerMap = new Map(
                customers.map((customer) => [customer.id, customer])
            );

            const results = await Promise.all(
                tickets.map(async (ticket) => {
                    try {
                        const ticketMessages = await apiClient<ApiTicketMessage[]>(
                            `/api/v1/tickets/${ticket.id}/messages`,
                            {
                                signal,
                                cache: "no-store",
                            }
                        );

                        const latestMessage = ticketMessages[ticketMessages.length - 1];

                        return {
                            ticket,
                            customer: customerMap.get(ticket.customer_id),
                            lastMessage: latestMessage?.body ?? ticket.description,
                            lastMessageAt: latestMessage?.created_at ?? ticket.updated_at,
                        };
                    } catch (err) {
                        if (
                            signal?.aborted ||
                            (err instanceof ApiError &&
                                err.code === "REQUEST_CANCELLED")
                        ) {
                            throw err;
                        }

                        return {
                            ticket,
                            customer: customerMap.get(ticket.customer_id),
                            lastMessage: ticket.description,
                            lastMessageAt: ticket.updated_at,
                        };
                    }
                })
            );

            if (signal?.aborted) return;

            results.sort(
                (a, b) =>
                    new Date(b.lastMessageAt).getTime() -
                    new Date(a.lastMessageAt).getTime()
            );

            setConversations(results);

            setSelectedTicketId((current) => {
                if (
                    current !== null &&
                    results.some((item) => item.ticket.id === current)
                ) {
                    return current;
                }

                return results[0]?.ticket.id ?? null;
            });
        } catch (err) {
            if (
                signal?.aborted ||
                (err instanceof ApiError && err.code === "REQUEST_CANCELLED")
            ) {
                return;
            }

            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to load Inbox conversations."
            );
        } finally {
            if (!signal?.aborted) {
                setLoading(false);
            }
        }
    }, []);

    useEffect(() => {
        const controller = new AbortController();

        void loadConversations(controller.signal);

        return () => controller.abort();
    }, [loadConversations]);

    const loadMessages = useCallback(
        async (ticketId: number, signal?: AbortSignal) => {
            try {
                setMessagesLoading(true);
                setMessageError("");
                setMessages([]);

                const data = await apiClient<ApiTicketMessage[]>(
                    `/api/v1/tickets/${ticketId}/messages`,
                    {
                        signal,
                        cache: "no-store",
                    }
                );

                if (signal?.aborted) return;

                const selected = conversations.find(
                    (item) => item.ticket.id === ticketId
                );

                const mappedMessages: Message[] = data.map((message) => ({
                    id: String(message.id),
                    conversationId: String(message.ticket_id),
                    senderType: message.sender_type,
                    senderName:
                        message.sender_type === "customer"
                            ? selected?.customer?.name ?? "Customer"
                            : message.sender_id === currentUser?.id
                                ? currentUser.full_name
                                : "Support Agent",
                    content: message.body,
                    createdAt: message.created_at,
                    status: "sent",
                }));

                setMessages(mappedMessages);
            } catch (err) {
                if (
                    signal?.aborted ||
                    (err instanceof ApiError && err.code === "REQUEST_CANCELLED")
                ) {
                    return;
                }

                setMessageError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load ticket messages."
                );
            } finally {
                if (!signal?.aborted) {
                    setMessagesLoading(false);
                }
            }
        },
        [conversations, currentUser?.id, currentUser?.full_name]
    );

    useEffect(() => {
        if (selectedTicketId === null) {
            setMessages([]);
            return;
        }

        const controller = new AbortController();

        void loadMessages(selectedTicketId, controller.signal);

        return () => controller.abort();
    }, [selectedTicketId, loadMessages]);

    const filteredConversations = useMemo(() => {
        const query = search.trim().toLowerCase();

        if (!query) return conversations;

        return conversations.filter(({ ticket, customer }) =>
            [
                String(ticket.id),
                ticket.subject,
                ticket.description,
                customer?.name ?? "",
                customer?.email ?? "",
            ].some((value) => value.toLowerCase().includes(query))
        );
    }, [conversations, search]);

    const handleSendMessage = async (content: string) => {
        if (!selectedConversation || !currentUser) {
            throw new Error("Your authenticated user session is unavailable.");
        }

        const ticketId = selectedConversation.ticket.id;

        await apiClient<ApiTicketMessage>(
            `/api/v1/tickets/${ticketId}/messages`,
            {
                method: "POST",
                body: JSON.stringify({
                    sender_type: "agent",
                    sender_id: currentUser.id,
                    body: content,
                }),
            }
        );

        const updatedMessages = await apiClient<ApiTicketMessage[]>(
            `/api/v1/tickets/${ticketId}/messages`,
            {
                cache: "no-store",
            }
        );

        setMessages(
            updatedMessages.map((message) => ({
                id: String(message.id),
                conversationId: String(message.ticket_id),
                senderType: message.sender_type,
                senderName:
                    message.sender_type === "customer"
                        ? selectedConversation.customer?.name ?? "Customer"
                        : message.sender_id === currentUser.id
                            ? currentUser.full_name
                            : "Support Agent",
                content: message.body,
                createdAt: message.created_at,
                status: "sent",
            }))
        );

        setConversations((previous) =>
            previous.map((item) =>
                item.ticket.id === ticketId
                    ? {
                        ...item,
                        lastMessage: content,
                        lastMessageAt: new Date().toISOString(),
                    }
                    : item
            )
        );
    };

    return (
        <div className="space-y-6">
            <div className="flex items-start justify-between gap-4">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight">
                        Support Inbox
                    </h1>
                    <p className="text-sm text-muted-foreground">
                        Customer conversations managed by AI and human support agents.
                    </p>
                </div>

                <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void loadConversations()}
                    disabled={loading}
                >
                    <RefreshCw className="mr-2 h-4 w-4" />
                    Refresh
                </Button>
            </div>

            {error && (
                <div className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
                    {error}
                </div>
            )}

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3 h-[700px]">
                <Card className="flex h-full flex-col shadow-xs">
                    <CardHeader className="border-b py-4">
                        <div className="flex items-center justify-between">
                            <CardTitle className="text-base">
                                Conversations
                            </CardTitle>
                            <Badge variant="secondary">
                                {conversations.length}
                            </Badge>
                        </div>

                        <div className="relative mt-2">
                            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                            <Input
                                value={search}
                                onChange={(event) => setSearch(event.target.value)}
                                placeholder="Search tickets or customers..."
                                className="pl-9 text-xs"
                            />
                        </div>
                    </CardHeader>

                    <CardContent className="flex-1 overflow-y-auto p-0 divide-y">
                        {loading ? (
                            <p className="p-4 text-sm text-muted-foreground">
                                Loading conversations...
                            </p>
                        ) : filteredConversations.length === 0 ? (
                            <div className="p-6 text-center text-sm text-muted-foreground">
                                No conversations found.
                            </div>
                        ) : (
                            filteredConversations.map((conversation) => {
                                const { ticket, customer } = conversation;

                                return (
                                    <button
                                        type="button"
                                        key={ticket.id}
                                        onClick={() => setSelectedTicketId(ticket.id)}
                                        className={`w-full p-4 text-left transition-colors ${selectedTicketId === ticket.id
                                                ? "bg-muted/60"
                                                : "hover:bg-muted/30"
                                            }`}
                                    >
                                        <div className="flex items-start justify-between gap-2">
                                            <div className="min-w-0 space-y-1">
                                                <p className="truncate text-sm font-semibold">
                                                    {customer?.name ?? "Unknown Customer"}
                                                </p>
                                                <p className="truncate text-xs text-muted-foreground">
                                                    {ticket.subject}
                                                </p>
                                                <p className="truncate text-xs text-muted-foreground">
                                                    {conversation.lastMessage}
                                                </p>
                                            </div>

                                            <span className="shrink-0 text-[10px] text-muted-foreground">
                                                {formatRelativeTime(conversation.lastMessageAt)}
                                            </span>
                                        </div>

                                        <div className="mt-2 flex items-center justify-between gap-2">
                                            <Badge variant={statusVariant(ticket.status)}>
                                                {statusLabel(ticket.status)}
                                            </Badge>
                                            <span className="text-[10px] text-muted-foreground">
                                                #{ticket.id}
                                            </span>
                                        </div>
                                    </button>
                                );
                            })
                        )}
                    </CardContent>
                </Card>

                <div className="flex h-full flex-col lg:col-span-2">
                    {selectedConversation ? (
                        <>
                            <div className="mb-3 flex items-center justify-between gap-3 rounded-lg border bg-card p-3">
                                <div className="min-w-0">
                                    <p className="truncate text-sm font-semibold">
                                        {selectedConversation.customer?.name ??
                                            "Unknown Customer"}
                                    </p>
                                    <p className="truncate text-xs text-muted-foreground">
                                        {selectedConversation.customer?.email ??
                                            "No customer email"}
                                    </p>
                                    <p className="mt-1 truncate text-xs text-muted-foreground">
                                        Ticket #{selectedConversation.ticket.id}:{" "}
                                        {selectedConversation.ticket.subject}
                                    </p>
                                </div>

                                <Badge
                                    variant={statusVariant(
                                        selectedConversation.ticket.status
                                    )}
                                >
                                    {statusLabel(selectedConversation.ticket.status)}
                                </Badge>
                            </div>

                            {messageError && (
                                <div className="mb-3 rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
                                    {messageError}
                                </div>
                            )}

                            {messagesLoading ? (
                                <Card className="flex flex-1 items-center justify-center">
                                    <p className="text-sm text-muted-foreground">
                                        Loading messages...
                                    </p>
                                </Card>
                            ) : (
                                <ChatWindow
                                    key={selectedConversation.ticket.id}
                                    conversationId={String(
                                        selectedConversation.ticket.id
                                    )}
                                    initialMessages={messages}
                                    currentSenderType="agent"
                                    currentSenderName={currentUser?.full_name ?? "Agent"}
                                    onSendMessage={handleSendMessage}
                                />
                            )}
                        </>
                    ) : (
                        <Card className="flex h-full flex-col items-center justify-center text-muted-foreground">
                            <MessageSquare className="mb-2 h-10 w-10 opacity-40" />
                            <p className="text-sm">
                                {loading
                                    ? "Loading Inbox..."
                                    : "Select a conversation to view its messages."}
                            </p>
                        </Card>
                    )}
                </div>
            </div>
        </div>
    );
}
