
"use client";

import React, { useState, useRef, useEffect } from "react";

import {
    Send,
    Bot,
    User,
    FileText,
    Loader2,
    Headset,
} from "lucide-react";

import {
    Message,
    SenderType,
    Citation,
} from "../../types/conversation";

import { Button } from "../ui/button";
import { Input } from "../ui/input";

import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
} from "../ui/card";

import { Badge } from "../ui/badge";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export interface ChatReply {
    content: string;
    citations?: Citation[];
}

export interface ChatWindowProps {
    conversationId: string;
    initialMessages?: Message[];
    onSendMessage?: (
        content: string
    ) => Promise<ChatReply | void> | ChatReply | void;
    isStreaming?: boolean;
    streamedMessages?: Message[];
    currentSenderType?: SenderType;
    currentSenderName?: string;
}

export function ChatWindow({
    conversationId,
    initialMessages = [],
    onSendMessage,
    isStreaming = false,
    currentSenderType = "customer",
    currentSenderName,
}: ChatWindowProps) {
    const [messages, setMessages] =
        useState<Message[]>(initialMessages);

    const [inputContent, setInputContent] = useState("");
    const [isSending, setIsSending] = useState(false);
    const [sendError, setSendError] = useState("");

    const messagesEndRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        setMessages(initialMessages);
        setSendError("");
    }, [conversationId, initialMessages]);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({
            behavior: "smooth",
        });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages, isStreaming, isSending]);

    const handleSend = async (
        event: React.FormEvent
    ) => {
        event.preventDefault();

        const content = inputContent.trim();

        if (!content || isSending || isStreaming) {
            return;
        }

        const optimisticMessage: Message = {
            id: `local_${Date.now()}`,
            conversationId,
            senderType: currentSenderType,
            senderName: currentSenderName,
            content,
            createdAt: new Date().toISOString(),
            status: "sending",
        };

        setMessages((previous) => [
            ...previous,
            optimisticMessage,
        ]);

        setInputContent("");
        setIsSending(true);
        setSendError("");

        try {
            if (!onSendMessage) {
                throw new Error(
                    "Chat service is not configured."
                );
            }

            const reply = await onSendMessage(content);

            setMessages((previous) =>
                previous.map((message) =>
                    message.id === optimisticMessage.id
                        ? {
                            ...message,
                            status: "sent",
                        }
                        : message
                )
            );

            if (reply && reply.content?.trim()) {
                const aiMessage: Message = {
                    id: `ai_${Date.now()}`,
                    conversationId,
                    senderType: "ai",
                    senderName: "SupportPilot Agent",
                    content: reply.content.trim(),
                    createdAt: new Date().toISOString(),
                    citations: reply.citations ?? [],
                    status: "delivered",
                };

                setMessages((previous) => [
                    ...previous,
                    aiMessage,
                ]);
            }
        } catch (error) {
            setMessages((previous) =>
                previous.map((message) =>
                    message.id === optimisticMessage.id
                        ? {
                            ...message,
                            status: "failed",
                        }
                        : message
                )
            );

            setSendError(
                error instanceof Error
                    ? error.message
                    : "Unable to send the message."
            );

            setInputContent(content);
        } finally {
            setIsSending(false);
        }
    };

    return (
        <Card className="mx-auto flex h-[650px] w-full max-w-4xl flex-col shadow-md">
            <CardHeader className="border-b bg-muted/40 py-4">
                <div className="flex items-center justify-between">
                    <CardTitle className="flex items-center gap-2 text-base font-semibold">
                        {currentSenderType === "agent" ? (
                            <Headset className="h-5 w-5 text-primary" />
                        ) : (
                            <Bot className="h-5 w-5 text-primary" />
                        )}

                        {currentSenderType === "agent"
                            ? "Customer Conversation"
                            : "SupportPilot Live Session"}
                    </CardTitle>

                    <Badge variant="outline" className="text-xs">
                        ID: {conversationId}
                    </Badge>
                </div>
            </CardHeader>

            <CardContent className="flex-1 space-y-4 overflow-y-auto p-4">
                {messages.length === 0 ? (
                    <div className="flex h-full flex-col items-center justify-center space-y-2 text-muted-foreground">
                        <Bot className="h-10 w-10 text-muted-foreground/60" />

                        <p className="text-sm">
                            No messages yet. Start the conversation below!
                        </p>
                    </div>
                ) : (
                    messages.map((message) => {
                        const isCurrentSender =
                            message.senderType === currentSenderType;

                        return (
                            <div
                                key={message.id}
                                className={`flex items-start gap-3 ${isCurrentSender
                                    ? "flex-row-reverse"
                                    : "flex-row"
                                    }`}
                            >
                                <div
                                    className={`flex h-8 w-8 shrink-0 select-none items-center justify-center rounded-full text-white ${message.senderType === "customer"
                                        ? "bg-primary"
                                        : message.senderType === "ai"
                                            ? "bg-emerald-600"
                                            : "bg-blue-600"
                                        }`}
                                >
                                    {message.senderType === "customer" ? (
                                        <User className="h-4 w-4" />
                                    ) : (
                                        <Bot className="h-4 w-4" />
                                    )}
                                </div>

                                <div
                                    className={`max-w-[75%] rounded-lg border p-3 text-sm shadow-sm ${isCurrentSender
                                        ? "border-primary bg-primary text-primary-foreground"
                                        : "bg-muted text-foreground"
                                        }`}
                                >
                                    <div className="mb-1 text-[10px] uppercase tracking-wider opacity-75">
                                        {message.senderName ??
                                            message.senderType}
                                    </div>

                                    <div className="text-sm leading-relaxed">
                                        <ReactMarkdown
                                            remarkPlugins={[remarkGfm]}
                                            components={{
                                                p: ({ children }) => (
                                                    <p className="mb-2 last:mb-0">{children}</p>
                                                ),
                                                strong: ({ children }) => (
                                                    <strong className="font-semibold">{children}</strong>
                                                ),
                                                h1: ({ children }) => (
                                                    <h1 className="mb-2 text-lg font-bold">{children}</h1>
                                                ),
                                                h2: ({ children }) => (
                                                    <h2 className="mb-2 text-base font-bold">{children}</h2>
                                                ),
                                                h3: ({ children }) => (
                                                    <h3 className="mb-2 text-sm font-bold">{children}</h3>
                                                ),
                                                ol: ({ children }) => (
                                                    <ol className="my-2 list-decimal space-y-1 pl-5">
                                                        {children}
                                                    </ol>
                                                ),
                                                ul: ({ children }) => (
                                                    <ul className="my-2 list-disc space-y-1 pl-5">
                                                        {children}
                                                    </ul>
                                                ),
                                                li: ({ children }) => (
                                                    <li className="pl-1">{children}</li>
                                                ),
                                            }}
                                        >
                                            {message.content}
                                        </ReactMarkdown>
                                    </div>

                                    {message.status === "sending" && (
                                        <p className="mt-2 text-[10px] opacity-70">
                                            Sending...
                                        </p>
                                    )}

                                    {message.status === "failed" && (
                                        <p className="mt-2 text-[10px] text-destructive">
                                            Message failed to send.
                                        </p>
                                    )}

                                    {message.citations &&
                                        message.citations.length > 0 && (
                                            <div className="mt-3 space-y-1.5 border-t border-border/60 pt-2">
                                                <div className="flex items-center gap-1 text-[11px] font-semibold opacity-80">
                                                    <FileText className="h-3 w-3" />
                                                    Sources / Citations:
                                                </div>

                                                {message.citations.map(
                                                    (citation) => (
                                                        <div
                                                            key={citation.id}
                                                            className="rounded border bg-background/80 p-1.5 text-xs text-foreground"
                                                        >
                                                            <div className="text-[11px] font-medium text-primary">
                                                                {citation.title}
                                                            </div>

                                                            <div className="text-[10px] text-muted-foreground">
                                                                Document ID:{" "}
                                                                {citation.documentId}
                                                            </div>

                                                            {citation.snippet && (
                                                                <div className="mt-1 text-[10px] text-muted-foreground">
                                                                    {citation.snippet}
                                                                </div>
                                                            )}
                                                        </div>
                                                    )
                                                )}
                                            </div>
                                        )}
                                </div>
                            </div>
                        );
                    })
                )}

                {(isStreaming || isSending) && (
                    <div className="flex items-center gap-2 py-2 text-xs text-muted-foreground">
                        <Loader2 className="h-4 w-4 animate-spin text-primary" />

                        <span>
                            AI is processing your request...
                        </span>
                    </div>
                )}

                <div ref={messagesEndRef} />
            </CardContent>

            <div className="border-t bg-background p-4">
                {sendError && (
                    <p className="mb-2 text-xs text-destructive">
                        {sendError}
                    </p>
                )}

                <form
                    onSubmit={handleSend}
                    className="flex items-center gap-2"
                >
                    <Input
                        value={inputContent}
                        onChange={(event) =>
                            setInputContent(event.target.value)
                        }
                        placeholder={
                            currentSenderType === "agent"
                                ? "Reply to customer..."
                                : "Type your message to SupportPilot AI..."
                        }
                        className="flex-1"
                        disabled={isStreaming || isSending}
                    />

                    <Button
                        type="submit"
                        disabled={
                            isStreaming ||
                            isSending ||
                            !inputContent.trim()
                        }
                    >
                        {isSending ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                            <Send className="h-4 w-4" />
                        )}
                    </Button>
                </form>
            </div>
        </Card>
    );
}
