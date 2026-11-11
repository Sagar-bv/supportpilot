"use client";

import React, { useState } from "react";
import { Send, Paperclip } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface MessageComposerProps {
    onSend: (text: string) => void;
}

export function MessageComposer({ onSend }: MessageComposerProps) {
    const [text, setText] = useState("");

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        if (!text.trim()) return;
        onSend(text);
        setText("");
    };

    return (
        <div className="p-3 border-t bg-background">
            <form onSubmit={handleSubmit} className="flex items-center gap-2">
                <Button type="button" variant="ghost" size="icon" className="h-9 w-9 text-muted-foreground shrink-0">
                    <Paperclip className="h-4 w-4" />
                </Button>
                <Input
                    placeholder="Type your reply..."
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    className="text-xs h-9 flex-1"
                />
                <Button type="submit" size="sm" className="h-9 gap-1.5 px-4">
                    <Send className="h-3.5 w-3.5" /> Send
                </Button>
            </form>
        </div>
    );
}