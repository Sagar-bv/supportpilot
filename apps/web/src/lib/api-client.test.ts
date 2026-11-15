
import {
    afterEach,
    beforeEach,
    describe,
    expect,
    it,
    vi,
} from "vitest";

import { clearAuthSession } from "./session";

vi.mock("./env", () => ({
    env: {
        apiBaseUrl: "http://localhost:8000/",
    },
}));

vi.mock("./session", () => ({
    getAuthToken: vi.fn(() => "test-token"),
    clearAuthSession: vi.fn(),
}));

import { apiClient } from "./api-client";

describe("apiClient", () => {
    beforeEach(() => {
        vi.stubGlobal("fetch", vi.fn());
    });

    afterEach(() => {
        vi.useRealTimers();
        vi.unstubAllGlobals();
        vi.clearAllMocks();
    });

    it("sends a successful authenticated request", async () => {
        vi.mocked(fetch).mockResolvedValue(
            new Response(JSON.stringify({ id: 1 }), {
                status: 200,
                headers: {
                    "Content-Type": "application/json",
                },
            })
        );

        const result = await apiClient<{ id: number }>(
            "/api/v1/tickets"
        );

        expect(result).toEqual({ id: 1 });

        expect(fetch).toHaveBeenCalledWith(
            "http://localhost:8000/api/v1/tickets",
            expect.objectContaining({
                headers: expect.any(Headers),
            })
        );

        const requestOptions = vi.mocked(fetch).mock.calls[0][1];

        expect(
            new Headers(requestOptions?.headers).get("Authorization")
        ).toBe("Bearer test-token");
    });

    it("normalizes trailing and leading slashes in URLs", async () => {
        vi.mocked(fetch).mockResolvedValue(
            new Response(JSON.stringify([]), {
                status: 200,
            })
        );

        await apiClient("/api/v1/customers", {
            auth: false,
        });

        expect(fetch).toHaveBeenCalledWith(
            "http://localhost:8000/api/v1/customers",
            expect.any(Object)
        );
    });

    it("returns an empty object for HTTP 204", async () => {
        vi.mocked(fetch).mockResolvedValue(
            new Response(null, {
                status: 204,
            })
        );

        const result = await apiClient("/api/v1/tickets/1", {
            method: "DELETE",
        });

        expect(result).toEqual({});
    });

    it("reports caller cancellation correctly", async () => {
        vi.mocked(fetch).mockImplementation((_input, options) => {
            return new Promise((_resolve, reject) => {
                const signal = options?.signal;

                const rejectAbort = () => {
                    reject(
                        new DOMException("Aborted", "AbortError")
                    );
                };

                if (signal?.aborted) {
                    rejectAbort();
                    return;
                }

                signal?.addEventListener("abort", rejectAbort, {
                    once: true,
                });
            });
        });

        const controller = new AbortController();

        const request = apiClient("/api/v1/tickets", {
            signal: controller.signal,
        });

        const resultPromise = request.then(
            (value) => ({ value, error: null }),
            (error: unknown) => ({ value: null, error })
        );

        controller.abort();

        const result = await resultPromise;

        expect(result.error).toMatchObject({
            status: 499,
            code: "REQUEST_CANCELLED",
        });
    });

    it("reports request timeout correctly", async () => {
        vi.useFakeTimers();

        vi.mocked(fetch).mockImplementation((_input, options) => {
            return new Promise((_resolve, reject) => {
                const signal = options?.signal;

                const rejectAbort = () => {
                    reject(
                        new DOMException("Aborted", "AbortError")
                    );
                };

                if (signal?.aborted) {
                    rejectAbort();
                    return;
                }

                signal?.addEventListener("abort", rejectAbort, {
                    once: true,
                });
            });
        });

        const controller = new AbortController();

        const request = apiClient("/api/v1/tickets", {
            signal: controller.signal,
            timeoutMs: 1000,
        });

        const resultPromise = request.then(
            (value) => ({ value, error: null }),
            (error: unknown) => ({ value: null, error })
        );

        await vi.advanceTimersByTimeAsync(1000);

        const result = await resultPromise;

        expect(result.error).toMatchObject({
            status: 408,
            code: "REQUEST_TIMEOUT",
        });

        expect(controller.signal.aborted).toBe(false);
    });

    it("preserves HTTP error details", async () => {
        vi.mocked(fetch).mockResolvedValue(
            new Response(
                JSON.stringify({
                    detail: "Ticket not found",
                }),
                {
                    status: 404,
                    headers: {
                        "Content-Type": "application/json",
                    },
                }
            )
        );

        await expect(
            apiClient("/api/v1/tickets/999")
        ).rejects.toMatchObject({
            status: 404,
            code: "HTTP_ERROR",
            message: "Ticket not found",
        });
    });

    it("clears the session when an authenticated request returns 401", async () => {
        window.history.replaceState({}, "", "/login");

        vi.mocked(fetch).mockResolvedValue(
            new Response(
                JSON.stringify({
                    detail: "Not authenticated",
                }),
                {
                    status: 401,
                    headers: {
                        "Content-Type": "application/json",
                    },
                }
            )
        );

        await expect(
            apiClient("/api/v1/tickets")
        ).rejects.toMatchObject({
            status: 401,
            message: "Not authenticated",
        });

        expect(clearAuthSession).toHaveBeenCalledOnce();
    });

    it("does not clear the session for an unauthenticated 401 response", async () => {
        vi.mocked(fetch).mockResolvedValue(
            new Response(
                JSON.stringify({
                    detail: "Invalid credentials",
                }),
                {
                    status: 401,
                    headers: {
                        "Content-Type": "application/json",
                    },
                }
            )
        );

        await expect(
            apiClient("/api/v1/auth/login", {
                method: "POST",
                auth: false,
                body: JSON.stringify({
                    email: "test@example.com",
                    password: "invalid-password",
                }),
            })
        ).rejects.toMatchObject({
            status: 401,
            message: "Invalid credentials",
        });

        expect(clearAuthSession).not.toHaveBeenCalled();
    });
});
