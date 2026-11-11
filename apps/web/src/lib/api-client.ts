import { env } from './env';
import { ApiErrorResponse } from '../types/api';

export interface ApiClientOptions extends RequestInit {
    token?: string;
    tenantId?: string;
    timeoutMs?: number;
}

export class ApiError extends Error {
    constructor(public status: number, public code: string, message: string, public details?: Record<string, any>) {
        super(message);
        this.name = 'ApiError';
    }
}

/**
 * Centralized typed API client for SupportPilot frontend.
 * Handles headers, bearer tokens, tenant context propagation, timeouts, and error normalization.
 */
export async function apiClient<T>(endpoint: string, options: ApiClientOptions = {}): Promise<T> {
    const { token, tenantId, timeoutMs = 15000, headers: customHeaders, ...fetchOptions } = options;

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

    const headers: Record<string, string> = {
        'Content-Type': 'application/json',
        ...(customHeaders as Record<string, string>),
    };

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    if (tenantId) {
        headers['X-Tenant-ID'] = tenantId;
    }

    const url = `${env.apiBaseUrl}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;

    try {
        const response = await fetch(url, {
            ...fetchOptions,
            headers,
            signal: fetchOptions.signal || controller.signal,
        });

        clearTimeout(timeoutId);

        if (!response.ok) {
            let errorBody: ApiErrorResponse | null = null;
            try {
                errorBody = await response.json();
            } catch {
                // Response was not JSON
            }

            throw new ApiError(
                response.status,
                errorBody?.error?.code || 'HTTP_ERROR',
                errorBody?.error?.message || `Request failed with status ${response.status}`,
                errorBody?.error?.details
            );
        }

        if (response.status === 204) {
            return {} as T;
        }

        return await response.json();
    } catch (error: any) {
        clearTimeout(timeoutId);
        if (error.name === 'AbortError') {
            throw new ApiError(408, 'REQUEST_TIMEOUT', 'The request timed out or was cancelled.');
        }
        if (error instanceof ApiError) {
            throw error;
        }
        throw new ApiError(500, 'NETWORK_ERROR', error.message || 'A network error occurred.');
    }
}