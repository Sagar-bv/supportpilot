"use client";

import React, { useState } from "react";
import { Bot, Sparkles, RefreshCw, Sliders, Shield, Zap } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { ChatWindow } from "@/components/chat/chat-window";

export default function PlaygroundPage() {
    const [temperature, setTemperature] = useState(0.2);
    const [model, setModel] = useState("gpt-4o");

    const playgroundMessages = [
        {
            id: "pg_1",
            conversationId: "playground_session",
            senderType: "ai" as const,
            senderName: "SupportPilot Agent",
            content: "Hello! I am your AI support assistant sandbox. Test out queries regarding our RAG knowledge base or rate limits.",
            createdAt: new Date().toISOString(),
            status: "delivered" as const,
        },
    ];

    return (
        <div className="space-y-6">
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight">AI Agent Playground</h1>
                    <p className="text-sm text-muted-foreground">
                        Test prompt configurations, RAG retrieval thresholds, and streaming LLM responses in real-time.
                    </p>
                </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 h-[700px]">
                {/* Configuration Sidebar */}
                <Card className="lg:col-span-1 shadow-xs flex flex-col">
                    <CardHeader>
                        <CardTitle className="text-base flex items-center gap-2">
                            <Sliders className="h-4 w-4 text-primary" /> Agent Parameters
                        </CardTitle>
                        <CardDescription className="text-xs">Customize agent runtime behavior.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-6 flex-1">
                        <div className="space-y-2">
                            <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                                LLM Model
                            </label>
                            <select
                                value={model}
                                onChange={(e) => setModel(e.target.value)}
                                className="w-full h-9 rounded-md border border-input bg-background px-3 text-xs shadow-xs focus-visible:outline-hidden focus-visible:ring-1 focus-visible:ring-ring"
                            >
                                <option value="gpt-4o">GPT-4o (Recommended)</option>
                                <option value="claude-3-5-sonnet">Claude 3.5 Sonnet</option>
                                <option value="llama-3-70b">Llama 3 70B (Local)</option>
                            </select>
                        </div>

                        <div className="space-y-2">
                            <div className="flex justify-between text-xs">
                                <span className="font-semibold text-muted-foreground uppercase tracking-wider">Temperature</span>
                                <span className="font-mono">{temperature}</span>
                            </div>
                            <input
                                type="range"
                                min="0"
                                max="1"
                                step="0.1"
                                value={temperature}
                                onChange={(e) => setTemperature(parseFloat(e.target.value))}
                                className="w-full accent-primary"
                            />
                            <p className="text-[11px] text-muted-foreground">Lower values yield more deterministic factual responses.</p>
                        </div>

                        <div className="space-y-2 pt-4 border-t">
                            <div className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-2">
                                Active Safeguards
                            </div>
                            <div className="flex items-center gap-2 text-xs text-muted-foreground">
                                <Shield className="h-3.5 w-3.5 text-emerald-600" /> PII Masking Enabled
                            </div>
                            <div className="flex items-center gap-2 text-xs text-muted-foreground">
                                <Zap className="h-3.5 w-3.5 text-emerald-600" /> Vector Similarity Strict
                            </div>
                        </div>
                    </CardContent>
                </Card>

                {/* Live Playground Chat */}
                <div className="lg:col-span-3 flex flex-col h-full">
                    <ChatWindow conversationId="playground_session" initialMessages={playgroundMessages} />
                </div>
            </div>
        </div>
    );
}