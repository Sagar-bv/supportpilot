
/**
 * Shared Ticket Management types.
 * Compatible with the SupportPilot ticket API and existing UI.
 */

export type TicketStatus =
    | "open"
    | "in_progress"
    | "waiting_on_customer"
    | "resolved"
    | "closed";

export type TicketPriority = "low" | "medium" | "high" | "urgent";

export interface Ticket {
    id: string;
    tenantId: string;
    title: string;
    subject: string;
    description: string;
    status: TicketStatus;
    priority: TicketPriority;
    customerEmail: string;
    customerName: string;
    assigneeId?: string;
    assigneeName?: string;
    createdAt: string;
    updatedAt: string;
}

export interface TicketUpdatePayload {
    status?: TicketStatus;
    priority?: TicketPriority;
    assigneeId?: string;
}
