import { env } from "./env";

export class SSEClient {
    private eventSource: EventSource | null = null;
    private url: string;

    constructor(endpoint: string = "/stream") {
        const token = typeof window !== "undefined" ? localStorage.getItem("sp_auth_token") : "";
        const tenantId = typeof window !== "undefined" ? localStorage.getItem("sp_tenant_id") : "";

        // Append query params for auth/tenant if needed by SSE endpoint
        this.url = `${env.apiUrl}${endpoint}?tenant=${tenantId}&token=${token}`;
    }

    public connect(onMessage: (data: any) => void, onError?: (error: Event) => void) {
        if (typeof window === "undefined") return;

        this.eventSource = new EventSource(this.url);

        this.eventSource.onmessage = (event) => {
            try {
                const parsedData = JSON.parse(event.data);
                onMessage(parsedData);
            } catch {
                onMessage(event.data);
            }
        };

        if (onError) {
            this.eventSource.onerror = (error) => {
                onError(error);
            };
        }
    }

    public disconnect() {
        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }
    }
}