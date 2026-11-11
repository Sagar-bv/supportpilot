"use client";

import React from "react";

interface PageContainerProps {
    children: React.ReactNode;
    className?: string;
}

export function PageContainer({ children, className = "" }: PageContainerProps) {
    return (
        <div className={`flex-1 p-6 md:p-8 max-w-7xl w-full mx-auto overflow-y-auto space-y-6 ${className}`}>
            {children}
        </div>
    );
}