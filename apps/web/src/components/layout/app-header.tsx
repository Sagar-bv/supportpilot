"use client";

import React from "react";
import Link from "next/link";
import { LogOut, Menu, Bell, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function AppHeader() {
    return (
        <header className="h-16 border-b bg-background px-6 flex items-center justify-between sticky top-0 z-40">
            <div className="flex items-center gap-4 flex-1">
                <div className="relative max-w-sm w-full hidden sm:block">
                    <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
                    <Input placeholder="Search across tickets, documents, and chats..." className="pl-8 text-xs h-9 bg-muted/30" />
                </div>
            </div>

            <div className="flex items-center gap-3">
                <Button variant="outline" size="icon" className="h-9 w-9 text-muted-foreground">
                    <Bell className="h-4 w-4" />
                </Button>
                <Link href="/auth/login">
                    <Button variant="ghost" size="sm" className="gap-2 text-xs text-muted-foreground hover:text-destructive">
                        <LogOut className="h-4 w-4" /> Sign Out
                    </Button>
                </Link>
            </div>
        </header>
    );
}