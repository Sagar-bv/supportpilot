/**
 * Shared Knowledge Base and Document Ingestion types.
 * Aligned with api.md and agents.md specifications.
 */

export type IngestionStatus = 'pending' | 'processing' | 'indexed' | 'failed';

export interface KnowledgeDocument {
    id: string;
    tenantId: string;
    title: string;
    fileName: string;
    fileSize: number;
    mimeType: string;
    status: IngestionStatus;
    chunkCount?: number;
    errorMessage?: string;
    createdAt: string;
    updatedAt: string;
}

export interface DocumentUploadResponse {
    documentId: string;
    status: IngestionStatus;
    message: string;
}

export interface KnowledgeSearchQuery {
    query: string;
    limit?: number;
    threshold?: number;
}