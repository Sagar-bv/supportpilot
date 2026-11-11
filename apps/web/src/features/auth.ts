export interface User {
    id: string;
    email: string;
    fullName: string;
    tenantId: string;
    role: "admin" | "agent" | "viewer";
}

export const getCurrentUser = (): User | null => {
    if (typeof window === "undefined") return null;

    const storedUser = localStorage.getItem("sp_user");
    if (storedUser) {
        try {
            return JSON.parse(storedUser);
        } catch {
            return null;
        }
    }

    // Fallback mock user for development
    return {
        id: "usr_1",
        email: "sarah.connor@acme.com",
        fullName: "Sarah Connor",
        tenantId: "acme-corp",
        role: "admin",
    };
};

export const setAuthSession = (token: string, user: User) => {
    if (typeof window === "undefined") return;
    localStorage.setItem("sp_auth_token", token);
    localStorage.setItem("sp_tenant_id", user.tenantId);
    localStorage.setItem("sp_user", JSON.stringify(user));
};

export const clearAuthSession = () => {
    if (typeof window === "undefined") return;
    localStorage.removeItem("sp_auth_token");
    localStorage.removeItem("sp_tenant_id");
    localStorage.removeItem("sp_user");
};