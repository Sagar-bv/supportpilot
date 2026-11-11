/**
 * Safe public environment configuration validator.
 * Ensures server-only values are never exposed to browser-accessible code.
 */
export const env = {
    apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000',
    wsUrl: process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000/ws',
} as const;