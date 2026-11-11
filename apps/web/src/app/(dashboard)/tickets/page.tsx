
"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { TicketList } from "@/components/tickets/ticket-list";
import type { Ticket } from "@/types/ticket";

interface ApiTicket {
    id: number;
    tenant_id: number;
    customer_id: number;
    assignee_id: number | null;
    subject: string;
    description: string;
    status: Ticket["status"];
    priority: Ticket["priority"];
    created_at: string;
    updated_at: string;
}

const API_URL =
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    "http://localhost:8000/api/v1";

export default function TicketsPage() {
    const router = useRouter();

    const [tickets, setTickets] = useState<Ticket[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [showForm, setShowForm] = useState(false);
    const [submitting, setSubmitting] = useState(false);
    const [subject, setSubject] = useState("");
    const [description, setDescription] = useState("");
    const [customerId, setCustomerId] = useState("1");
    const [priority, setPriority] = useState<Ticket["priority"]>("medium");

    const loadTickets = useCallback(async (signal?: AbortSignal) => {
        try {
            setLoading(true);
            setError("");

            const response = await fetch(
                `${API_URL}/tickets?tenant_id=1`,
                { signal }
            );

            if (!response.ok) {
                throw new Error(`Unable to load tickets (${response.status})`);
            }

            const data: ApiTicket[] = await response.json();

            setTickets(
                data.map((ticket) => ({
                    id: String(ticket.id),
                    tenantId: String(ticket.tenant_id),
                    title: ticket.subject,
                    subject: ticket.subject,
                    description: ticket.description,
                    status: ticket.status,
                    priority: ticket.priority,
                    customerEmail: `Customer #${ticket.customer_id}`,
                    customerName: `Customer #${ticket.customer_id}`,
                    assigneeId: ticket.assignee_id
                        ? String(ticket.assignee_id)
                        : undefined,
                    createdAt: ticket.created_at,
                    updatedAt: ticket.updated_at,
                }))
            );
        } catch (err) {
            if (err instanceof Error && err.name !== "AbortError") {
                setError(err.message);
            }
        } finally {
            if (!signal?.aborted) {
                setLoading(false);
            }
        }
    }, []);

    useEffect(() => {
        const controller = new AbortController();
        void loadTickets(controller.signal);

        return () => controller.abort();
    }, [loadTickets]);

    async function handleCreateTicket(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();

        const parsedCustomerId = Number(customerId);

        if (!Number.isInteger(parsedCustomerId) || parsedCustomerId <= 0) {
            setError("Enter a valid positive customer ID.");
            return;
        }

        try {
            setSubmitting(true);
            setError("");

            const response = await fetch(`${API_URL}/tickets`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    tenant_id: 1,
                    customer_id: parsedCustomerId,
                    subject: subject.trim(),
                    description: description.trim(),
                    priority,
                }),
            });

            const result = await response.json().catch(() => null);

            if (!response.ok) {
                const detail = result?.detail;
                const message =
                    typeof detail === "string"
                        ? detail
                        : Array.isArray(detail)
                            ? detail.map((item: { msg?: string }) => item.msg).join(", ")
                            : `Unable to create ticket (${response.status})`;

                throw new Error(message);
            }

            setSubject("");
            setDescription("");
            setCustomerId("1");
            setPriority("medium");
            setShowForm(false);

            await loadTickets();
        } catch (err) {
            setError(
                err instanceof Error ? err.message : "An unexpected error occurred."
            );
        } finally {
            setSubmitting(false);
        }
    }

    return (
        <div className="space-y-6">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight">
                        Support Tickets
                    </h1>
                    <p className="text-sm text-muted-foreground">
                        Manage escalated customer issues, triage priority queues,
                        and assign human agents.
                    </p>
                </div>

                <button
                    type="button"
                    onClick={() => {
                        setError("");
                        setShowForm((current) => !current);
                    }}
                    className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90"
                >
                    {showForm ? "Cancel" : "+ Create Ticket"}
                </button>
            </div>

            {error && (
                <div
                    role="alert"
                    className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive"
                >
                    {error}
                </div>
            )}

            {showForm && (
                <form
                    onSubmit={handleCreateTicket}
                    className="space-y-4 rounded-xl border bg-card p-5 shadow-sm"
                >
                    <h2 className="text-lg font-semibold">Create a support ticket</h2>

                    <div className="grid gap-4 sm:grid-cols-2">
                        <div className="space-y-2 sm:col-span-2">
                            <label htmlFor="ticket-subject" className="text-sm font-medium">
                                Subject
                            </label>
                            <input
                                id="ticket-subject"
                                value={subject}
                                onChange={(event) => setSubject(event.target.value)}
                                required
                                maxLength={255}
                                placeholder="Briefly describe the issue"
                                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                            />
                        </div>

                        <div className="space-y-2 sm:col-span-2">
                            <label htmlFor="ticket-description" className="text-sm font-medium">
                                Description
                            </label>
                            <textarea
                                id="ticket-description"
                                value={description}
                                onChange={(event) => setDescription(event.target.value)}
                                required
                                rows={4}
                                placeholder="Describe the customer's problem..."
                                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                            />
                        </div>

                        <div className="space-y-2">
                            <label htmlFor="ticket-customer" className="text-sm font-medium">
                                Customer ID
                            </label>
                            <input
                                id="ticket-customer"
                                type="number"
                                min="1"
                                step="1"
                                required
                                value={customerId}
                                onChange={(event) => setCustomerId(event.target.value)}
                                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                            />
                            <p className="text-xs text-muted-foreground">
                                Use an existing customer ID in this tenant.
                            </p>
                        </div>

                        <div className="space-y-2">
                            <label htmlFor="ticket-priority" className="text-sm font-medium">
                                Priority
                            </label>
                            <select
                                id="ticket-priority"
                                value={priority}
                                onChange={(event) =>
                                    setPriority(event.target.value as Ticket["priority"])
                                }
                                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                            >
                                <option value="low">Low</option>
                                <option value="medium">Medium</option>
                                <option value="high">High</option>
                                <option value="urgent">Urgent</option>
                            </select>
                        </div>
                    </div>

                    <div className="flex justify-end gap-3">
                        <button
                            type="button"
                            onClick={() => setShowForm(false)}
                            disabled={submitting}
                            className="rounded-md border px-4 py-2 text-sm hover:bg-muted disabled:opacity-50"
                        >
                            Cancel
                        </button>
                        <button
                            type="submit"
                            disabled={submitting}
                            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
                        >
                            {submitting ? "Creating..." : "Create Ticket"}
                        </button>
                    </div>
                </form>
            )}

            {loading ? (
                <p className="text-muted-foreground">Loading tickets...</p>
            ) : (
                <TicketList
                    tickets={tickets}
                    onSelectTicket={(ticketId) => router.push(`/tickets/${ticketId}`)}
                />
            )}
        </div>
    );
}
