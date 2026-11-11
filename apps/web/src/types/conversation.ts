/**
 * Shared conversation, message, and citation types.
 * Aligned with api.md and agents.md specifications.
 */

export type SenderType = 'customer' | 'agent' | 'ai';

export type ConversationStatus = 'open' | 'pending' | 'resolved' | 'closed';

export interface Citation {
    id: string;
    documentId: string;
    title: string;
    snippet: string;
    score?: number;
}

export interface Message {
    id: string;
    conversationId: string;
    senderType: SenderType;
    senderName?: string;
    content: string;
    createdAt: string;
    citations?: Citation[];
    status?: 'sending' | 'sent' | 'delivered' | 'failed';
}

export interface Conversation {
    id: string;
    tenantId: string;
    customerEmail: string;
    customerName: string;
    subject: string;
    status: ConversationStatus;
    assigneeId?: string;
    assigneeName?: string;
    createdAt: string;
    updatedAt: string;
    lastMessage?: string;
}

export type StreamEventType = 'token' | 'citation' | 'complete' | 'error';

export interface StreamEventPayload {
    type: StreamEventType;
    text?: string;
    citations?: Citation[];
    error?: string;
}