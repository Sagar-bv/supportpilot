
import type { AuthenticatedUser } from "@/types/api";

const TOKEN_KEY = "sp_auth_token";
const USER_KEY = "sp_user";
const EXPIRES_AT_KEY = "sp_auth_expires_at";

function isBrowser(): boolean {
    return typeof window !== "undefined";
}

/**
 * Validate the structure and field types of a stored user.
 */
function isAuthenticatedUser(value: unknown): value is AuthenticatedUser {
    if (typeof value !== "object" || value === null) {
        return false;
    }

    const user = value as Record<string, unknown>;

    return (
        typeof user.id === "number" &&
        Number.isSafeInteger(user.id) &&
        user.id > 0 &&
        typeof user.tenant_id === "number" &&
        Number.isSafeInteger(user.tenant_id) &&
        user.tenant_id > 0 &&
        typeof user.full_name === "string" &&
        user.full_name.trim().length > 0 &&
        typeof user.email === "string" &&
        user.email.trim().length > 0 &&
        typeof user.role === "string" &&
        user.role.trim().length > 0
    );
}

/**
 * Store the authenticated user's session.
 */
export function setAuthSession(
    token: string,
    user: AuthenticatedUser,
    expiresIn: number
): void {
    if (!isBrowser()) return;

    if (
        typeof token !== "string" ||
        !token.trim() ||
        !Number.isFinite(expiresIn) ||
        expiresIn <= 0 ||
        !isAuthenticatedUser(user)
    ) {
        clearAuthSession();
        throw new Error("Invalid authentication session data.");
    }

    const expiresAt = Date.now() + expiresIn * 1000;

    if (!Number.isFinite(expiresAt)) {
        clearAuthSession();
        throw new Error("Invalid session expiration time.");
    }

    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, JSON.stringify(user));
    localStorage.setItem(EXPIRES_AT_KEY, String(expiresAt));
}

/**
 * Return the access token if the session has not expired.
 */
export function getAuthToken(): string | null {
    if (!isBrowser()) return null;

    const token = localStorage.getItem(TOKEN_KEY);
    const expiresAt = Number(localStorage.getItem(EXPIRES_AT_KEY));

    if (
        !token ||
        !Number.isFinite(expiresAt) ||
        expiresAt <= Date.now()
    ) {
        clearAuthSession();
        return null;
    }

    return token;
}

/**
 * Return the stored user if its structure is valid.
 */
export function getStoredUser(): AuthenticatedUser | null {
    if (!isBrowser()) return null;

    const rawUser = localStorage.getItem(USER_KEY);

    if (!rawUser) {
        clearAuthSession();
        return null;
    }

    try {
        const user: unknown = JSON.parse(rawUser);

        if (!isAuthenticatedUser(user)) {
            clearAuthSession();
            return null;
        }

        return user;
    } catch {
        clearAuthSession();
        return null;
    }
}

/**
 * Check whether both the token and stored user are valid.
 */
export function isSessionValid(): boolean {
    return getAuthToken() !== null && getStoredUser() !== null;
}

/**
 * Remove all locally stored authentication data.
 */
export function clearAuthSession(): void {
    if (!isBrowser()) return;

    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    localStorage.removeItem(EXPIRES_AT_KEY);
}
