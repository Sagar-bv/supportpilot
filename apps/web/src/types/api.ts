
/**
 * Shared API request and response types.
 * Authentication contracts match the FastAPI backend.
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

/**
 * FastAPI error response.
 * Validation errors may return an array in `detail`.
 */
export interface ApiErrorResponse {
    detail?: string | Array<{
        loc?: Array<string | number>;
        msg?: string;
        type?: string;
    }>;
    error?: {
        code?: string;
        message?: string;
        details?: Record<string, unknown>;
    };
}

/**
 * POST /api/v1/auth/login
 */
export interface LoginRequest {
    email: string;
    password: string;
}

/**
 * POST /api/v1/auth/register
 */
export interface RegisterRequest {
    organization_name: string;
    full_name: string;
    email: string;
    password: string;
}

/**
 * POST /api/v1/auth/login
 * POST /api/v1/auth/register
 */
export interface TokenResponse {
    access_token: string;
    token_type: string;
    expires_in: number;
}

/**
 * GET /api/v1/auth/me
 */
export interface AuthenticatedUser {
    id: number;
    tenant_id: number;
    full_name: string;
    email: string;
    role: string;
}


/**
 * Customer API contracts.
 * GET /api/v1/customers
 * POST /api/v1/customers
 * GET /api/v1/customers/{customer_id}
 */
export interface Customer {
    id: number;
    tenant_id: number;
    name: string;
    email: string;
    created_at: string;
}

export interface CustomerCreateRequest {
    name: string;
    email: string;
}


/**
 * Legacy frontend interfaces.
 * Retained temporarily while existing auth code is migrated.
 */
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
