"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
    LayoutDashboard,
    Inbox,
    FileText,
    Bot,
    LifeBuoy,
    BarChart3,
    Settings,
    LogOut,
    ChevronDown,
    Building2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

export function AppSidebar() {
    const pathname = usePathname();

    const navigation = [
        { name: "Overview", href: "/overview", icon: LayoutDashboard },
        { name: "Inbox", href: "/inbox", icon: Inbox },
        { name: "Knowledge Base", href: "/knowledge-base", icon: FileText },
        { name: "Playground", href: "/playground", icon: Bot },
        { name: "Tickets", href: "/tickets", icon: LifeBuoy },
        { name: "Analytics", href: "/analytics", icon: BarChart3 },
        { name: "Settings", href: "/settings", icon: Settings },
    ];

    return (
        <aside className="w-64 border-r bg-background flex flex-col h-screen sticky top-0">
            {/* Brand Logo */}
            <div className="h-16 border-b px-6 flex items-center justify-between">
                <Link href="/overview" className="flex items-center gap-2">
                    <div className="h-8 w-8 rounded-lg bg-primary text-primary-foreground flex items-center justify-center font-bold">
                        SP
                    </div>
                    <span className="font-bold tracking-tight text-base">SupportPilot</span>
                </Link>
            </div>

            {/* Tenant Switcher Context */}
            <div className="p-4 border-b bg-muted/30 mx-3 my-3 rounded-lg flex items-center justify-between">
                <div className="flex items-center gap-2.5 overflow-hidden">
                    <div className="h-7 w-7 rounded bg-muted flex items-center justify-center text-muted-foreground shrink-0 border">
                        <Building2 className="h-3.5 w-3.5" />
                    </div>
                    <div className="space-y-0.5 truncate">
                        <div className="text-[10px] uppercase font-semibold text-muted-foreground tracking-wider leading-none">
                            Workspace
                        </div>
                        <div className="text-xs font-semibold truncate">Acme Corp</div>
                    </div>
                </div>
                <Badge className="bg-emerald-600/10 text-emerald-600 hover:bg-emerald-600/20 border-emerald-600/20 text-[10px] px-1.5 py-0">
                    Active
                </Badge>
            </div>

            {/* Navigation Links */}
            <nav className="flex-1 px-3 space-y-1 overflow-y-auto">
                {navigation.map((item) => {
                    const Icon = item.icon;
                    const isActive = pathname === item.href || pathname?.startsWith(`${item.href}/`);
                    return (
                        <Link
                            key={item.href}
                            href={item.href}
                            className={`flex items-center gap-3 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${isActive
                                    ? "bg-primary text-primary-foreground shadow-xs font-semibold"
                                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                                }`}
                        >
                            <Icon className="h-4 w-4 shrink-0" />
                            <span>{item.name}</span>
                        </Link>
                    );
                })}
            </nav>

            {/* User / Logout Section */}
            <div className="p-3 border-t">
                <Link href="/auth/login">
                    <Button
                        variant="ghost"
                        size="sm"
                        className="w-full justify-start gap-2 text-xs text-muted-foreground hover:text-destructive hover:bg-destructive/10"
                    >
                        <LogOut className="h-4 w-4" /> Sign Out
                    </Button>
                </Link>
            </div>
        </aside>
    );
}