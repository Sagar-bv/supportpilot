"use client";

import React from "react";
import { Wifi, WifiOff, AlertTriangle } from "lucide-react";

interface WidgetConnectionStatusProps {
    status: "connected" | "connecting" | "disconnected";
}

export function WidgetConnectionStatus({ status }: WidgetConnectionStatusProps) {
    if (status === "connected") return null;

    return (
        <div className={`px-3 py-1.5 text-[11px] flex items-center justify-center gap-1.5 font-medium ${status === "connecting" ? "bg-amber-500/10 text-amber-600 border-b border-amber-500/20" : "bg-destructive/10 text-destructive border-b border-destructive/20"
            }`}>
            {status === "connecting" ? (
                <>
                    <WifiOff className="h-3 w-3 animate-pulse" /> Reconnecting to live session...
                </>
            ) : (
                <>
                    <AlertTriangle className="h-3 w-3" /> Connection lost. Retrying...
                </>
            )}
        </div>
    );
}