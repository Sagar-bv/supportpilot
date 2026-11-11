"use client";

import React from "react";
import { CheckCircle2, Clock, AlertCircle, Database } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";

interface DocumentStatusProps {
    totalDocs: number;
    indexedDocs: number;
    processingDocs: number;
    vectorCount: string;
}

export function DocumentStatus({ totalDocs, indexedDocs, processingDocs, vectorCount }: DocumentStatusProps) {
    return (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card className="shadow-xs">
                <CardContent className="p-4 flex items-center justify-between">
                    <div>
                        <p className="text-xs text-muted-foreground font-medium">Total Documents</p>
                        <h4 className="text-xl font-bold mt-1">{totalDocs}</h4>
                    </div>
                    <div className="h-9 w-9 rounded-lg bg-muted flex items-center justify-center text-muted-foreground">
                        <Database className="h-4 w-4" />
                    </div>
                </CardContent>
            </Card>

            <Card className="shadow-xs">
                <CardContent className="p-4 flex items-center justify-between">
                    <div>
                        <p className="text-xs text-muted-foreground font-medium">Fully Indexed</p>
                        <h4 className="text-xl font-bold mt-1 text-emerald-600">{indexedDocs}</h4>
                    </div>
                    <div className="h-9 w-9 rounded-lg bg-emerald-500/10 flex items-center justify-center text-emerald-600">
                        <CheckCircle2 className="h-4 w-4" />
                    </div>
                </CardContent>
            </Card>

            <Card className="shadow-xs">
                <CardContent className="p-4 flex items-center justify-between">
                    <div>
                        <p className="text-xs text-muted-foreground font-medium">Vector Embeddings</p>
                        <h4 className="text-xl font-bold mt-1">{vectorCount}</h4>
                    </div>
                    <div className="h-9 w-9 rounded-lg bg-primary/10 flex items-center justify-center text-primary">
                        <Clock className="h-4 w-4" />
                    </div>
                </CardContent>
            </Card>
        </div>
    );
}