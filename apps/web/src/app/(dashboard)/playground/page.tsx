
"use client";

import React, { useMemo } from "react";
import {
    Sliders,
    Shield,
    Zap,
} from "lucide-react";

import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    CardDescription,
} from "@/components/ui/card";

import { ChatWindow } from "@/components/chat/chat-window";
import { apiClient } from "@/lib/api-client";
import type { Citation } from "@/types/conversation";

interface WorkflowCitation {
    title?: string;
    document_id?: number | string;
    version?: number;
    chunk_id?: number | string;
}

interface WorkflowExecuteResponse {
    workflow_id: string;
    status:
    | "received"
    | "running"
    | "awaiting_approval"
    | "awaiting_review"
    | "completed"
    | "failed"
    | "handed_off";
    current_agent: string | null;
    completed_agents: string[];
    answer: string | null;
    citations: WorkflowCitation[];
    failure_code: string | null;
}

interface PlaygroundReply {
    content: string;
    citations: Citation[];
}

function mapCitations(
    citations: WorkflowCitation[] | undefined
): Citation[] {
    if (!Array.isArray(citations)) {
        return [];
    }

    return citations
        .filter(
            (citation) =>
                citation &&
                citation.document_id !== undefined &&
                citation.chunk_id !== undefined
        )
        .map((citation) => ({
            id: String(citation.chunk_id),
            documentId: String(citation.document_id),
            title: citation.title || "Knowledge Base Source",
            snippet: "",
        }));
}

function getWorkflowError(response: WorkflowExecuteResponse): string {
    if (response.status === "awaiting_review") {
        return "The request requires further review and could not be answered automatically.";
    }

    if (response.status === "awaiting_approval") {
        return "The request is waiting for approval.";
    }

    if (response.status === "handed_off") {
        return "The request was handed off and does not have an automated answer yet.";
    }

    if (response.status === "failed") {
        return `The AI workflow failed (${response.failure_code || "unknown error"}).`;
    }

    return "The AI workflow did not return a completed answer.";
}

export default function PlaygroundPage() {
    const playgroundMessages = useMemo(
        () => [
            {
                id: "pg_1",
                conversationId: "playground_session",
                senderType: "ai" as const,
                senderName: "SupportPilot Agent",
                content:
                    "Hello! I am your AI support assistant sandbox. Test out queries regarding our RAG knowledge base or rate limits.",
                createdAt: new Date().toISOString(),
                status: "delivered" as const,
            },
        ],
        []
    );

    const handleSendMessage = async (
        content: string
    ): Promise<PlaygroundReply> => {
        const response =
            await apiClient<WorkflowExecuteResponse>(
                "/api/v1/workflows/execute",
                {
                    method: "POST",
                    body: JSON.stringify({
                        message: content,
                    }),
                    timeoutMs: 90000,
                }
            );

        if (
            response.status !== "completed" ||
            !response.answer?.trim()
        ) {
            throw new Error(getWorkflowError(response));
        }

        return {
            content: response.answer.trim(),
            citations: mapCitations(response.citations),
        };
    };

    return (
        <div className="space-y-6">
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight">
                        AI Agent Playground
                    </h1>

                    <p className="text-sm text-muted-foreground">
                        Test the support workflow and knowledge-grounded responses.
                    </p>
                </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 h-[700px]">
                <Card className="lg:col-span-1 shadow-xs flex flex-col">
                    <CardHeader>
                        <CardTitle className="text-base flex items-center gap-2">
                            <Sliders className="h-4 w-4 text-primary" />
                            Agent Parameters
                        </CardTitle>

                        <CardDescription className="text-xs">
                            Runtime configuration managed by the backend.
                        </CardDescription>
                    </CardHeader>

                    <CardContent className="space-y-6 flex-1">
                        <div className="space-y-2">
                            <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                                LLM Configuration
                            </label>

                            <div className="rounded-md border p-3 space-y-2">
                                <p className="text-sm font-medium">
                                    Backend-managed configuration
                                </p>

                                <p className="text-xs text-muted-foreground">
                                    Provider selection, model and generation
                                    parameters are controlled by backend
                                    environment variables and services.
                                </p>
                            </div>
                        </div>

                        <div className="space-y-3 pt-4 border-t">
                            <div className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                                Verified Capabilities
                            </div>

                            <div className="flex items-start gap-2 text-xs text-muted-foreground">
                                <Shield className="h-3.5 w-3.5 text-emerald-600 mt-0.5 shrink-0" />
                                <span>
                                    Tenant-scoped knowledge retrieval
                                </span>
                            </div>

                            <div className="flex items-start gap-2 text-xs text-muted-foreground">
                                <Zap className="h-3.5 w-3.5 text-emerald-600 mt-0.5 shrink-0" />
                                <span>
                                    Hybrid retrieval with cross-encoder reranking
                                </span>
                            </div>

                            <div className="text-xs text-muted-foreground">
                                Relevance cutoff: 0.0
                            </div>

                            <div className="flex items-center justify-between gap-2 text-xs">
                                <span className="text-muted-foreground">
                                    PII masking
                                </span>

                                <span className="text-red-600 font-medium">
                                    Enabled for LLM prompts
                                </span>
                            </div>
                        </div>
                    </CardContent>
                </Card>

                <div className="lg:col-span-3 flex flex-col h-full">
                    <ChatWindow
                        conversationId="playground_session"
                        initialMessages={playgroundMessages}
                        onSendMessage={handleSendMessage}
                    />
                </div>
            </div>
        </div>
    );
}


