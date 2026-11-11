/**
 * Shared API request/response types, pagination, and error structures.
 * Aligned with database.md and api.md specifications.
 */

export interface PaginationParams {
    page?: number;
    limit?: number;
    cursor?: string;
}

export interface PaginatedResponse<T> {
    data: T[];
    total: number;
    page: number;
    limit: number;
    hasMore: boolean;
}

export interface ApiErrorResponse {
    error: {
        code: string;
        message: string;
        details?: Record<string, any>;
    };
}

export interface Tenant {
    id: string;
    name: string;
    slug: string;
    createdAt: string;
}

export interface User {
    id: string;
    email: string;
    name: string;
    role: 'admin' | 'agent' | 'viewer';
    tenantId: string;
    createdAt: string;
}