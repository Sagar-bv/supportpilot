
import { apiClient } from "./api-client";
import type {
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    AuthenticatedUser,
} from "../types/api";
import { setAuthSession } from "./session";

async function establishSession(
    tokenResponse: TokenResponse
): Promise<AuthenticatedUser> {
    const user = await apiClient<AuthenticatedUser>("/api/v1/auth/me", {
        method: "GET",
        token: tokenResponse.access_token,
    });

    setAuthSession(
        tokenResponse.access_token,
        user,
        tokenResponse.expires_in
    );

    return user;
}

export const authService = {
    async login(credentials: LoginRequest): Promise<AuthenticatedUser> {
        const tokenResponse = await apiClient<TokenResponse>(
            "/api/v1/auth/login",
            {
                method: "POST",
                auth: false,
                body: JSON.stringify(credentials),
            }
        );

        return establishSession(tokenResponse);
    },

    async register(
        registration: RegisterRequest
    ): Promise<AuthenticatedUser> {
        const tokenResponse = await apiClient<TokenResponse>(
            "/api/v1/auth/register",
            {
                method: "POST",
                auth: false,
                body: JSON.stringify(registration),
            }
        );

        return establishSession(tokenResponse);
    },

    async getCurrentUser(token: string): Promise<AuthenticatedUser> {
        return apiClient<AuthenticatedUser>("/api/v1/auth/me", {
            method: "GET",
            token,
        });
    },
};
