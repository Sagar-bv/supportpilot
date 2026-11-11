"use client";

import React from "react";
import { FileText, CheckCircle2, Clock, AlertCircle, Trash2, ExternalLink } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export interface DocumentItem {
    id: string;
    name: string;
    size: string;
    status: "indexed" | "processing" | "failed";
    updatedAt: string;
    chunksCount: number;
}

interface DocumentListProps {
    documents: DocumentItem[];
    onDelete?: (id: string) => void;
}

export function DocumentList({ documents, onDelete }: DocumentListProps) {
    if (documents.length === 0) {
        return (
            <div className="text-center py-12 border rounded-lg bg-muted/10">
                <FileText className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
                <h3 className="text-sm font-semibold">No documents indexed</h3>
                <p className="text-xs text-muted-foreground mt-1">Upload PDF, TXT, or Markdown documents to build your RAG index.</p>
            </div>
        );
    }

    return (
        <div className="space-y-3">
            {documents.map((doc) => (
                <Card key={doc.id} className="shadow-xs hover:bg-muted/20 transition-colors">
                    <CardContent className="p-4 flex items-center justify-between">
                        <div className="flex items-center gap-3">
                            <div className="h-9 w-9 rounded-lg bg-primary/10 text-primary flex items-center justify-center shrink-0">
                                <FileText className="h-4 w-4" />
                            </div>
                            <div className="space-y-0.5">
                                <h4 className="text-xs font-semibold text-foreground flex items-center gap-2">
                                    {doc.name}
                                    <span className="text-[10px] text-muted-foreground font-normal">({doc.size})</span>
                                </h4>
                                <div className="flex items-center gap-3 text-[11px] text-muted-foreground">
                                    <span>{doc.chunksCount} vectors embedded</span>
                                    <span>•</span>
                                    <span>Updated {doc.updatedAt}</span>
                                </div>
                            </div>
                        </div>

                        <div className="flex items-center gap-4">
                            {doc.status === "indexed" && (
                                <Badge className="bg-emerald-500/10 text-emerald-600 hover:bg-emerald-500/20 text-[10px] gap-1 border-emerald-500/20">
                                    <CheckCircle2 className="h-3 w-3" /> Indexed
                                </Badge>
                            )}
                            {doc.status === "processing" && (
                                <Badge className="bg-amber-500/10 text-amber-600 hover:bg-amber-500/20 text-[10px] gap-1 border-amber-500/20">
                                    <Clock className="h-3 w-3 animate-spin" /> Processing
                                </Badge>
                            )}
                            {doc.status === "failed" && (
                                <Badge className="bg-destructive/10 text-destructive hover:bg-destructive/20 text-[10px] gap-1 border-destructive/20">
                                    <AlertCircle className="h-3 w-3" /> Failed
                                </Badge>
                            )}

                            <Button
                                variant="ghost"
                                size="icon"
                                className="h-8 w-8 text-muted-foreground hover:text-destructive"
                                onClick={() => onDelete && onDelete(doc.id)}
                            >
                                <Trash2 className="h-4 w-4" />
                            </Button>
                        </div>
                    </CardContent>
                </Card>
            ))}
        </div>
    );
}