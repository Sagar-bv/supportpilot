import { apiClient } from './api-client';
import { User, Tenant } from '../types/api';

export interface LoginCredentials {
    email: string;
    password?: string;
    tenantSlug?: string;
}

export interface AuthResponse {
    user: User;
    tenant: Tenant;
    token: string;
}

/**
 * Authentication service helper module.
 * Uses typed API client and clearly separated mock fallback adapter for development.
 */
export const authService = {
    async login(credentials: LoginCredentials): Promise<AuthResponse> {
        try {
            return await apiClient<AuthResponse>('/api/v1/auth/login', {
                method: 'POST',
                body: JSON.stringify(credentials),
            });
        } catch (error) {
            // Fallback mock adapter for development/testing when backend auth endpoint is not active
            if (process.env.NODE_ENV === 'development' || process.env.NODE_ENV === 'test') {
                if (credentials.email === 'admin@supportpilot.local') {
                    return {
                        user: {
                            id: 'usr_mock_1',
                            email: credentials.email,
                            name: 'Mock Admin',
                            role: 'admin',
                            tenantId: 'tenant_mock_1',
                            createdAt: new Date().toISOString(),
                        },
                        tenant: {
                            id: 'tenant_mock_1',
                            name: 'Acme Support Tenant',
                            slug: 'acme',
                            createdAt: new Date().toISOString(),
                        },
                        token: 'mock-jwt-token-xyz',
                    };
                }
            }
            throw error;
        }
    },

    async getCurrentUser(token: string, tenantId: string): Promise<User> {
        return await apiClient<User>('/api/v1/auth/me', {
            method: 'GET',
            token,
            tenantId,
        });
    },
};