interface EnvConfig {
    apiUrl: string;
    wsUrl: string;
    sseUrl: string;
    environment: "development" | "staging" | "production";
}

export const env: EnvConfig = {
    apiUrl: process.env.NEXT_PUBLIC_API_URL || "https://api.supportpilot.io/v1",
    wsUrl: process.env.NEXT_PUBLIC_WS_URL || "wss://ws.supportpilot.io",
    sseUrl: process.env.NEXT_PUBLIC_SSE_URL || "https://api.supportpilot.io/v1/sse",
    environment: (process.env.NODE_ENV as "development" | "staging" | "production") || "development",
};