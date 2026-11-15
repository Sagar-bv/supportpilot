
import { env } from "./env";
import type { ApiErrorResponse } from "../types/api";
import { clearAuthSession, getAuthToken } from "./session";

export interface ApiClientOptions extends RequestInit {
    token?: string;
    auth?: boolean;
    timeoutMs?: number;
}

export class ApiError extends Error {
    constructor(
        public status: number,
        public code: string,
        message: string,
        public details?: unknown
    ) {
        super(message);
        this.name = "ApiError";
    }
}

function getErrorMessage(
    detail: ApiErrorResponse["detail"]
): string | null {
    if (typeof detail === "string") {
        return detail;
    }

    if (Array.isArray(detail)) {
        return (
            detail
                .map((item) => item.msg)
                .filter(
                    (message): message is string =>
                        typeof message === "string"
                )
                .join("; ") || null
        );
    }

    return null;
}

function buildApiUrl(endpoint: string): string {
    const baseUrl = env.apiBaseUrl.replace(/\/+$/, "");
    const normalizedEndpoint = endpoint.replace(/^\/+/, "");

    return `${baseUrl}/${normalizedEndpoint}`;
}

function isAbortError(error: unknown): boolean {
    return (
        typeof error === "object" &&
        error !== null &&
        "name" in error &&
        error.name === "AbortError"
    );
}

/**
 * Clear the local session and redirect when an authenticated
 * request receives an unauthorized response.
 */
function handleUnauthorized(authenticatedRequest: boolean): void {
    if (!authenticatedRequest || typeof window === "undefined") {
        return;
    }

    clearAuthSession();

    const currentPath = window.location.pathname;

    if (
        currentPath !== "/login" &&
        currentPath !== "/register"
    ) {
        window.location.replace("/login");
    }
}

/**
 * Centralized typed API client.
 * Authentication is derived from the stored session unless explicitly disabled.
 */
export async function apiClient<T>(
    endpoint: string,
    options: ApiClientOptions = {}
): Promise<T> {
    const {
        token,
        auth = true,
        timeoutMs = 15000,
        headers: customHeaders,
        signal: callerSignal,
        ...fetchOptions
    } = options;

    const controller = new AbortController();

    let timedOut = false;

    const abortFromCaller = () => {
        controller.abort();
    };

    if (callerSignal?.aborted) {
        controller.abort();
    } else {
        callerSignal?.addEventListener("abort", abortFromCaller, {
            once: true,
        });
    }

    const timeoutId = setTimeout(() => {
        timedOut = true;
        controller.abort();
    }, timeoutMs);

    const headers = new Headers(customHeaders);

    if (!headers.has("Content-Type") && fetchOptions.body) {
        headers.set("Content-Type", "application/json");
    }

    if (auth) {
        const accessToken = token ?? getAuthToken();

        if (accessToken) {
            headers.set("Authorization", `Bearer ${accessToken}`);
        }
    }

    try {
        const response = await fetch(buildApiUrl(endpoint), {
            ...fetchOptions,
            headers,
            signal: controller.signal,
        });

        if (!response.ok) {
            let errorBody: ApiErrorResponse | null = null;

            try {
                errorBody = await response.json();
            } catch {
                // The server did not return a JSON error response.
            }

            // Handle expired or invalid authentication tokens.
            if (response.status === 401) {
                handleUnauthorized(auth);
            }

            const detailMessage = getErrorMessage(errorBody?.detail);
            const legacyMessage = errorBody?.error?.message;

            throw new ApiError(
                response.status,
                errorBody?.error?.code ?? "HTTP_ERROR",
                detailMessage ??
                legacyMessage ??
                `Request failed with status ${response.status}`,
                errorBody?.error?.details ?? errorBody?.detail
            );
        }

        if (response.status === 204) {
            return {} as T;
        }

        return (await response.json()) as T;
    } catch (error: unknown) {
        if (error instanceof ApiError) {
            throw error;
        }

        if (isAbortError(error)) {
            if (callerSignal?.aborted) {
                throw new ApiError(
                    499,
                    "REQUEST_CANCELLED",
                    "The request was cancelled."
                );
            }

            if (timedOut) {
                throw new ApiError(
                    408,
                    "REQUEST_TIMEOUT",
                    "The request timed out."
                );
            }
        }

        const message =
            error instanceof Error
                ? error.message
                : "A network error occurred.";

        throw new ApiError(500, "NETWORK_ERROR", message);
    } finally {
        clearTimeout(timeoutId);
        callerSignal?.removeEventListener("abort", abortFromCaller);
    }
}
