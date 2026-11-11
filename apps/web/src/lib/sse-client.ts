import { env } from './env';
import { StreamEventPayload } from '../types/conversation';

export interface SseOptions {
    token?: string;
    tenantId?: string;
    onMessage: (event: StreamEventPayload) => void;
    onError?: (error: any) => void;
    onClose?: () => void;
}

/**
 * Server-Sent Events (SSE) client for real-time AI response streaming.
 * Handles headers via fetch polyfill/ReadableStream or EventSource alternative with custom authorization.
 */
export function createSseConnection(endpoint: string, options: SseOptions): () => void {
    const { token, tenantId, onMessage, onError, onClose } = options;
    const url = `${env.apiBaseUrl}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;

    const controller = new AbortController();

    async function connect() {
        try {
            const headers: Record<string, string> = {
                'Accept': 'text/event-stream',
                'Cache-Control': 'no-cache',
            };

            if (token) {
                headers['Authorization'] = `Bearer ${token}`;
            }

            if (tenantId) {
                headers['X-Tenant-ID'] = tenantId;
            }

            const response = await fetch(url, {
                method: 'GET',
                headers,
                signal: controller.signal,
            });

            if (!response.ok || !response.body) {
                throw new Error(`SSE Connection failed with status ${response.status}`);
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n');
                buffer = lines.pop() || '';

                for (const line of lines) {
                    const trimmed = line.trim();
                    if (trimmed.startsWith('data:')) {
                        const dataStr = trimmed.replace(/^data:\s*/, '');
                        if (dataStr === '[DONE]') {
                            onClose?.();
                            return;
                        }
                        try {
                            const parsed: StreamEventPayload = JSON.parse(dataStr);
                            onMessage(parsed);
                        } catch (err) {
                            console.error('Failed to parse SSE message JSON:', err);
                        }
                    }
                }
            }
        } catch (error: any) {
            if (error.name !== 'AbortError') {
                onError?.(error);
            }
        } finally {
            onClose?.();
        }
    }

    connect();

    // Return abort/cleanup function
    return () => {
        controller.abort();
    };
}