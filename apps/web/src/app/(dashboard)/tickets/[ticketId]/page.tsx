
"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api-client";
import type { TicketStatus, TicketPriority } from "@/types/ticket";

interface Ticket {
    id: number;
    tenant_id: number;
    customer_id: number;
    assignee_id: number | null;
    subject: string;
    description: string;
    status: TicketStatus;
    priority: TicketPriority;
    created_at: string;
    updated_at: string;
}

interface Customer {
    id: number;
    tenant_id: number;
    name: string;
    email: string;
    created_at: string;
}

interface Agent {
    id: number;
    tenant_id: number;
    full_name: string;
    email: string;
    role: string;
    is_active: boolean;
}

interface TicketMessage {
    id: number;
    ticket_id: number;
    sender_type: string;
    sender_id: number | null;
    body: string;
    created_at: string;
}

const statusOptions: { value: TicketStatus; label: string }[] = [
    { value: "open", label: "Open" },
    { value: "in_progress", label: "In Progress" },
    { value: "pending", label: "Pending" },
    { value: "resolved", label: "Resolved" },
    { value: "closed", label: "Closed" },
];

const priorityOptions: { value: TicketPriority; label: string }[] = [
    { value: "low", label: "Low" },
    { value: "medium", label: "Medium" },
    { value: "high", label: "High" },
    { value: "urgent", label: "Urgent" },
];

export default function TicketDetailPage() {
    const params = useParams<{ ticketId: string }>();
    const ticketId = params.ticketId;

    const [ticket, setTicket] = useState<Ticket | null>(null);
    const [customer, setCustomer] = useState<Customer | null>(null);
    const [agents, setAgents] = useState<Agent[]>([]);
    const [messages, setMessages] = useState<TicketMessage[]>([]);

    const [status, setStatus] = useState<TicketStatus>("open");
    const [priority, setPriority] = useState<TicketPriority>("medium");
    const [assigneeId, setAssigneeId] = useState("");
    const [reply, setReply] = useState("");

    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [sending, setSending] = useState(false);

    const [error, setError] = useState("");
    const [customerError, setCustomerError] = useState("");
    const [agentError, setAgentError] = useState("");
    const [messageError, setMessageError] = useState("");
    const [saveMessage, setSaveMessage] = useState("");
    const [replyMessage, setReplyMessage] = useState("");

    // Load ticket and its customer information.
    const loadTicket = useCallback(async () => {
        try {
            setLoading(true);
            setError("");
            setCustomerError("");
            setCustomer(null);

            if (!ticketId || ticketId === "undefined") {
                throw new Error("Invalid ticket ID.");
            }

            const data = await apiClient<Ticket>(
                `/api/v1/tickets/${encodeURIComponent(ticketId)}`
            );

            setTicket(data);
            setStatus(data.status);
            setPriority(data.priority);
            setAssigneeId(
                data.assignee_id === null
                    ? ""
                    : String(data.assignee_id)
            );

            try {
                const customerData = await apiClient<Customer>(
                    `/api/v1/customers/${data.customer_id}`,
                    { cache: "no-store" }
                );

                setCustomer(customerData);
            } catch (err) {
                setCustomerError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load customer information."
                );
            }
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to load ticket."
            );
        } finally {
            setLoading(false);
        }
    }, [ticketId]);

    // Load support agents belonging to the authenticated tenant.
    const loadAgents = useCallback(async () => {
        try {
            setAgentError("");

            const data = await apiClient<Agent[]>("/api/v1/users", {
                cache: "no-store",
            });

            setAgents(data);
        } catch (err) {
            setAgentError(
                err instanceof Error
                    ? err.message
                    : "Unable to load support agents."
            );
        }
    }, []);

    // Load conversation messages for this ticket.
    const loadMessages = useCallback(async () => {
        try {
            setMessageError("");

            const data = await apiClient<TicketMessage[]>(
                `/api/v1/tickets/${encodeURIComponent(ticketId)}/messages`
            );

            setMessages(data);
        } catch (err) {
            setMessageError(
                err instanceof Error
                    ? err.message
                    : "Unable to load conversation messages."
            );
        }
    }, [ticketId]);

    // Initial page loading.
    useEffect(() => {
        void Promise.all([
            loadTicket(),
            loadAgents(),
            loadMessages(),
        ]);
    }, [loadTicket, loadAgents, loadMessages]);

    // Save ticket status, priority, and assignment.
    async function saveChanges() {
        if (!ticket) return;

        try {
            setSaving(true);
            setError("");
            setSaveMessage("");

            const updated = await apiClient<Ticket>(
                `/api/v1/tickets/${ticket.id}`,
                {
                    method: "PATCH",
                    body: JSON.stringify({
                        status,
                        priority,
                        assignee_id:
                            assigneeId === ""
                                ? null
                                : Number(assigneeId),
                    }),
                }
            );

            setTicket(updated);
            setStatus(updated.status);
            setPriority(updated.priority);
            setAssigneeId(
                updated.assignee_id === null
                    ? ""
                    : String(updated.assignee_id)
            );

            setSaveMessage("Ticket changes saved successfully.");
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to save changes."
            );
        } finally {
            setSaving(false);
        }
    }

    // Send an agent reply to the ticket conversation.
    async function sendReply(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();

        if (!ticket || !reply.trim()) return;

        const senderId = ticket.assignee_id ?? agents[0]?.id;

        if (!senderId) {
            setMessageError(
                "Create an active support agent before replying."
            );
            return;
        }

        try {
            setSending(true);
            setMessageError("");
            setReplyMessage("");

            const result = await apiClient<TicketMessage>(
                `/api/v1/tickets/${ticket.id}/messages`,
                {
                    method: "POST",
                    body: JSON.stringify({
                        sender_type: "agent",
                        sender_id: senderId,
                        body: reply.trim(),
                    }),
                }
            );

            setMessages((previous) => [...previous, result]);
            setReply("");
            setReplyMessage("Reply sent successfully.");
        } catch (err) {
            setMessageError(
                err instanceof Error
                    ? err.message
                    : "Unable to send reply."
            );
        } finally {
            setSending(false);
        }
    }

    // Display the sender's name in the conversation.
    function senderName(message: TicketMessage) {
        if (message.sender_type === "customer") {
            return (
                customer?.name ??
                `Customer #${message.sender_id ?? "Unknown"}`
            );
        }

        const agent = agents.find(
            (item) => item.id === message.sender_id
        );

        return (
            agent?.full_name ??
            `Agent #${message.sender_id ?? "Unknown"}`
        );
    }

    if (loading) {
        return (
            <Card>
                <CardContent className="p-6">
                    <p className="text-muted-foreground">
                        Loading ticket...
                    </p>
                </CardContent>
            </Card>
        );
    }

    if (error && !ticket) {
        return (
            <Card>
                <CardContent className="space-y-4 p-6">
                    <p className="text-destructive">{error}</p>

                    <Button onClick={() => void loadTicket()}>
                        Try again
                    </Button>

                    <Link href="/tickets" className="block text-sm">
                        Back to tickets
                    </Link>
                </CardContent>
            </Card>
        );
    }

    if (!ticket) return null;

    return (
        <div className="space-y-6">
            <Link
                href="/tickets"
                className="text-sm text-muted-foreground hover:text-primary"
            >
                ← Back to tickets
            </Link>

            <Card>
                <CardHeader>
                    <div className="flex flex-wrap items-start justify-between gap-4">
                        <div className="space-y-1">
                            <p className="text-sm text-muted-foreground">
                                Ticket #{ticket.id}
                            </p>

                            <CardTitle className="text-xl">
                                {ticket.subject}
                            </CardTitle>
                        </div>

                        <Badge>
                            {statusOptions.find(
                                (item) => item.value === ticket.status
                            )?.label ?? ticket.status}
                        </Badge>
                    </div>
                </CardHeader>

                <CardContent className="space-y-6">
                    {/* Ticket summary */}
                    <div className="flex flex-wrap gap-2">
                        <Badge variant="secondary">
                            Priority: {ticket.priority}
                        </Badge>

                        <Badge variant="outline">
                            {customer
                                ? customer.name
                                : `Customer #${ticket.customer_id}`}
                        </Badge>

                        <Badge variant="outline">
                            {agents.find(
                                (agent) => agent.id === ticket.assignee_id
                            )?.full_name ??
                                (ticket.assignee_id
                                    ? `Assignee #${ticket.assignee_id}`
                                    : "Unassigned")}
                        </Badge>
                    </div>

                    {/* Customer information */}
                    <section className="space-y-2 border-b pb-5">
                        <h3 className="font-semibold">
                            Customer Information
                        </h3>

                        {customer ? (
                            <div className="rounded-lg border p-4 text-sm">
                                <p className="font-medium">
                                    {customer.name}
                                </p>

                                <p className="text-muted-foreground">
                                    {customer.email}
                                </p>

                                <p className="mt-1 text-xs text-muted-foreground">
                                    Customer ID: {customer.id}
                                </p>
                            </div>
                        ) : (
                            <p className="text-sm text-muted-foreground">
                                {customerError ||
                                    "Loading customer information..."}
                            </p>
                        )}
                    </section>

                    {/* Ticket updates */}
                    <section className="grid gap-4 border-b pb-5 sm:grid-cols-2">
                        <div className="space-y-2">
                            <label
                                htmlFor="ticket-status"
                                className="text-sm font-medium"
                            >
                                Update status
                            </label>

                            <select
                                id="ticket-status"
                                value={status}
                                onChange={(event) => {
                                    setStatus(
                                        event.target.value as TicketStatus
                                    );
                                    setSaveMessage("");
                                }}
                                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                            >
                                {statusOptions.map((item) => (
                                    <option
                                        key={item.value}
                                        value={item.value}
                                    >
                                        {item.label}
                                    </option>
                                ))}
                            </select>
                        </div>

                        <div className="space-y-2">
                            <label
                                htmlFor="ticket-priority"
                                className="text-sm font-medium"
                            >
                                Update priority
                            </label>

                            <select
                                id="ticket-priority"
                                value={priority}
                                onChange={(event) => {
                                    setPriority(
                                        event.target.value as TicketPriority
                                    );
                                    setSaveMessage("");
                                }}
                                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                            >
                                {priorityOptions.map((item) => (
                                    <option
                                        key={item.value}
                                        value={item.value}
                                    >
                                        {item.label}
                                    </option>
                                ))}
                            </select>
                        </div>

                        <div className="space-y-2 sm:col-span-2">
                            <label
                                htmlFor="ticket-assignee"
                                className="text-sm font-medium"
                            >
                                Assign support agent
                            </label>

                            <select
                                id="ticket-assignee"
                                value={assigneeId}
                                onChange={(event) => {
                                    setAssigneeId(event.target.value);
                                    setSaveMessage("");
                                }}
                                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                            >
                                <option value="">Unassigned</option>

                                {agents
                                    .filter((agent) => agent.is_active)
                                    .map((agent) => (
                                        <option
                                            key={agent.id}
                                            value={String(agent.id)}
                                        >
                                            {agent.full_name} ({agent.role})
                                        </option>
                                    ))}
                            </select>

                            {agentError && (
                                <p className="text-sm text-destructive">
                                    {agentError}
                                </p>
                            )}
                        </div>

                        <div className="space-y-2 sm:col-span-2">
                            <Button
                                onClick={saveChanges}
                                disabled={saving}
                            >
                                {saving ? "Saving..." : "Save Changes"}
                            </Button>

                            {saveMessage && (
                                <p
                                    role="status"
                                    className="text-sm text-green-700"
                                >
                                    {saveMessage}
                                </p>
                            )}

                            {error && (
                                <p
                                    role="alert"
                                    className="text-sm text-destructive"
                                >
                                    {error}
                                </p>
                            )}
                        </div>
                    </section>

                    {/* Ticket description */}
                    <section className="space-y-2">
                        <h3 className="font-semibold">
                            Description
                        </h3>

                        <p className="whitespace-pre-wrap text-sm leading-6 text-muted-foreground">
                            {ticket.description}
                        </p>
                    </section>

                    {/* Conversation */}
                    <section className="space-y-3 border-t pt-5">
                        <div>
                            <h3 className="text-lg font-semibold">
                                Conversation
                            </h3>

                            <p className="text-sm text-muted-foreground">
                                Messages for ticket #{ticket.id}
                            </p>
                        </div>

                        {messageError && (
                            <p
                                role="alert"
                                className="text-sm text-destructive"
                            >
                                {messageError}
                            </p>
                        )}

                        <div className="max-h-[420px] space-y-4 overflow-y-auto rounded-lg border p-4">
                            {messages.length === 0 ? (
                                <p className="text-sm text-muted-foreground">
                                    No messages yet. Send the first reply below.
                                </p>
                            ) : (
                                messages.map((message) => (
                                    <div
                                        key={message.id}
                                        className="rounded-lg bg-muted/50 p-3"
                                    >
                                        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                                            <span className="text-sm font-semibold">
                                                {senderName(message)}
                                            </span>

                                            <span className="text-xs text-muted-foreground">
                                                {new Date(
                                                    message.created_at
                                                ).toLocaleString()}
                                            </span>
                                        </div>

                                        <p className="whitespace-pre-wrap text-sm leading-6">
                                            {message.body}
                                        </p>
                                    </div>
                                ))
                            )}
                        </div>

                        {/* Reply form */}
                        <form
                            onSubmit={sendReply}
                            className="space-y-3"
                        >
                            <label
                                htmlFor="ticket-reply"
                                className="text-sm font-medium"
                            >
                                Write a reply
                            </label>

                            <textarea
                                id="ticket-reply"
                                value={reply}
                                onChange={(event) =>
                                    setReply(event.target.value)
                                }
                                placeholder="Type your response to the customer..."
                                maxLength={10000}
                                rows={4}
                                required
                                className="w-full resize-y rounded-md border bg-background px-3 py-2 text-sm"
                            />

                            <div className="flex flex-wrap items-center gap-3">
                                <Button
                                    type="submit"
                                    disabled={sending || !reply.trim()}
                                >
                                    {sending ? "Sending..." : "Send Reply"}
                                </Button>

                                {replyMessage && (
                                    <p
                                        role="status"
                                        className="text-sm text-green-700"
                                    >
                                        {replyMessage}
                                    </p>
                                )}
                            </div>
                        </form>
                    </section>

                    {/* Ticket timestamps */}
                    <section className="space-y-2 border-t pt-4 text-sm text-muted-foreground">
                        <p>
                            Created:{" "}
                            {new Date(ticket.created_at).toLocaleString()}
                        </p>

                        <p>
                            Last updated:{" "}
                            {new Date(ticket.updated_at).toLocaleString()}
                        </p>
                    </section>
                </CardContent>
            </Card>
        </div>
    );
}
