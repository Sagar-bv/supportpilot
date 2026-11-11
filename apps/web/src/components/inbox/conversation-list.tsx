"use client";

import React from "react";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { CardHeader } from "@/components/ui/card";

interface ConversationListProps {
    children: React.ReactNode;
    searchQuery?: string;
    onSearchChange?: (q: string) => void;
}

export function ConversationList({ children, searchQuery, onSearchChange }: ConversationListProps) {
    return (
        <div className="border rounded-lg shadow-xs flex flex-col h-[700px] overflow-hidden bg-background">
            <CardHeader className="border-b py-3 px-4">
                <div className="relative">
                    <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
                    <Input
                        placeholder="Search conversations..."
                        value={searchQuery}
                        onChange={(e) => onSearchChange && onSearchChange(e.target.value)}
                        className="pl-8 text-xs h-9 bg-muted/30"
                    />
                </div>
            </CardHeader>
            <div className="flex-1 overflow-y-auto divide-y">{children}</div>
        </div>
    );
}