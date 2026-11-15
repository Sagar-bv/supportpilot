
"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
    LayoutDashboard,
    Inbox,
    FileText,
    Bot,
    LifeBuoy,
    BarChart3,
    Settings,
    LogOut,
    Users,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { authService } from "@/lib/auth";
import {
    clearAuthSession,
    getAuthToken,
    getStoredUser,
} from "@/lib/session";
import type { AuthenticatedUser } from "@/types/api";

export default function DashboardLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    const pathname = usePathname();
    const router = useRouter();

    const [user, setUser] = useState<AuthenticatedUser | null>(null);
    const [isCheckingSession, setIsCheckingSession] = useState(true);

    useEffect(() => {
        let isMounted = true;

        async function validateSession() {
            const token = getAuthToken();
            const storedUser = getStoredUser();

            if (!token || !storedUser) {
                clearAuthSession();
                router.replace("/login");
                return;
            }

            try {
                const currentUser = await authService.getCurrentUser(token);

                if (isMounted) {
                    setUser(currentUser);
                    setIsCheckingSession(false);
                }
            } catch {
                clearAuthSession();

                if (isMounted) {
                    router.replace("/login");
                }
            }
        }

        validateSession();

        return () => {
            isMounted = false;
        };
    }, [router]);

    const handleLogout = () => {
        clearAuthSession();
        router.replace("/login");
    };

    const navItems = [
        { name: "Overview", href: "/overview", icon: LayoutDashboard },
        { name: "Inbox", href: "/inbox", icon: Inbox },
        { name: "Knowledge Base", href: "/knowledge-base", icon: FileText },
        { name: "Playground", href: "/playground", icon: Bot },
        { name: "Tickets", href: "/tickets", icon: LifeBuoy },
        { name: "Customers", href: "/customers", icon: Users },
        { name: "Analytics", href: "/analytics", icon: BarChart3 },
        { name: "Settings", href: "/settings", icon: Settings },
    ];

    if (isCheckingSession || !user) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-muted/20">
                <p className="text-sm text-muted-foreground">
                    Verifying your session...
                </p>
            </div>
        );
    }

    return (
        <div className="min-h-screen flex bg-muted/20">
            <aside className="w-64 border-r bg-background flex flex-col hidden md:flex sticky top-0 h-screen">
                <div className="p-6 border-b flex items-center justify-between">
                    <div className="flex items-center gap-2">
                        <div className="h-8 w-8 rounded-lg bg-primary text-primary-foreground flex items-center justify-center font-bold">
                            SP
                        </div>
                        <span className="font-bold tracking-tight">SupportPilot</span>
                    </div>
                </div>

                <div className="p-4 border-b bg-muted/30 mx-4 my-3 rounded-lg flex items-center justify-between">
                    <div className="space-y-0.5 min-w-0">
                        <div className="text-[10px] uppercase font-semibold text-muted-foreground tracking-wider">
                            Workspace
                        </div>
                        <div className="text-sm font-semibold truncate max-w-[140px]">
                            Tenant #{user.tenant_id}
                        </div>
                    </div>
                    <Badge className="bg-emerald-600 text-white text-[10px]">
                        Active
                    </Badge>
                </div>

                <nav className="flex-1 px-4 space-y-1 overflow-y-auto">
                    {navItems.map((item) => {
                        const Icon = item.icon;
                        const isActive =
                            pathname === item.href ||
                            pathname?.startsWith(`${item.href}/`);

                        return (
                            <Link
                                key={item.href}
                                href={item.href}
                                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${isActive
                                    ? "bg-primary text-primary-foreground shadow-xs"
                                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                                    }`}
                            >
                                <Icon className="h-4 w-4" />
                                {item.name}
                            </Link>
                        );
                    })}
                </nav>

                <div className="p-4 border-t space-y-3">
                    <div className="px-3">
                        <p className="text-sm font-medium truncate">
                            {user.full_name}
                        </p>
                        <p className="text-xs text-muted-foreground truncate">
                            {user.email}
                        </p>
                    </div>

                    <Button
                        variant="ghost"
                        className="w-full justify-start gap-2 text-muted-foreground hover:text-destructive"
                        onClick={handleLogout}
                    >
                        <LogOut className="h-4 w-4" />
                        Sign Out
                    </Button>
                </div>
            </aside>

            <div className="flex-1 flex flex-col min-w-0">
                <header className="h-16 border-b bg-background px-6 flex items-center justify-between sticky top-0 z-40 md:hidden">
                    <div className="flex items-center gap-2">
                        <div className="h-7 w-7 rounded-lg bg-primary text-primary-foreground flex items-center justify-center font-bold text-xs">
                            SP
                        </div>
                        <span className="font-bold text-sm">SupportPilot</span>
                    </div>

                    <Button
                        variant="ghost"
                        size="sm"
                        onClick={handleLogout}
                        aria-label="Sign out"
                    >
                        <LogOut className="h-4 w-4" />
                    </Button>
                </header>

                <main className="flex-1 p-6 md:p-8 max-w-7xl w-full mx-auto overflow-y-auto">
                    {children}
                </main>
            </div>
        </div>
    );
}
