import { env } from './env';

export interface WebSocketOptions {
    token?: string;
    tenantId?: string;
    onMessage: (data: any) => void;
    onError?: (event: Event) => void;
    onOpen?: (event: Event) => void;
    onClose?: (event: CloseEvent) => void;
}

/**
 * WebSocket client wrapper for real-time messaging and chat updates.
 * Manages connection lifecycle, auth query params, and auto-reconnection logic.
 */
export class WebSocketClient {
    private ws: WebSocket | null = null;
    private reconnectAttempts = 0;
    private maxReconnectAttempts = 5;
    private reconnectIntervalMs = 3000;
    private isIntentionalClose = false;

    constructor(private endpoint: string, private options: WebSocketOptions) { }

    public connect() {
        this.isIntentionalClose = false;
        const { token, tenantId } = this.options;

        const queryParams = new URLSearchParams();
        if (token) queryParams.set('token', token);
        if (tenantId) queryParams.set('tenantId', tenantId);

        const baseUrl = env.wsUrl || 'ws://localhost:8000/ws';
        const separator = baseUrl.includes('?') ? '&' : '?';
        const url = `${baseUrl}${this.endpoint.startsWith('/') ? this.endpoint : `/${this.endpoint}`}${queryParams.toString() ? `${separator}${queryParams.toString()}` : ''}`;

        try {
            this.ws = new WebSocket(url);

            this.ws.onopen = (event) => {
                this.reconnectAttempts = 0;
                this.options.onOpen?.(event);
            };

            this.ws.onmessage = (event) => {
                try {
                    const parsed = JSON.parse(event.data);
                    this.options.onMessage(parsed);
                } catch {
                    this.options.onMessage(event.data);
                }
            };

            this.ws.onerror = (event) => {
                this.options.onError?.(event);
            };

            this.ws.onclose = (event) => {
                this.options.onClose?.(event);
                if (!this.isIntentionalClose && this.reconnectAttempts < this.maxReconnectAttempts) {
                    this.reconnectAttempts++;
                    setTimeout(() => this.connect(), this.reconnectIntervalMs * this.reconnectAttempts);
                }
            };
        } catch (error: any) {
            this.options.onError?.(error);
        }
    }

    public send(data: any) {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(typeof data === 'string' ? data : JSON.stringify(data));
        } else {
            console.error('WebSocket is not connected. Message could not be sent.');
        }
    }

    public disconnect() {
        this.isIntentionalClose = true;
        if (this.ws) {
            this.ws.close();
            this.ws = null;
        }
    }
}