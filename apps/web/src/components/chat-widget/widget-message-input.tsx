"use client";

import React, { useState } from "react";
import { Send, Paperclip } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface WidgetMessageInputProps {
    onSend: (text: string) => void;
}

export function WidgetMessageInput({ onSend }: WidgetMessageInputProps) {
    const [input, setInput] = useState("");

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        if (!input.trim()) return;
        onSend(input);
        setInput("");
    };

    return (
        <form onSubmit={handleSubmit} className="p-3 border-t bg-background flex items-center gap-2">
            <Button type="button" variant="ghost" size="icon" className="h-9 w-9 text-muted-foreground shrink-0">
                <Paperclip className="h-4 w-4" />
            </Button>
            <Input
                placeholder="Type your message..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                className="text-xs h-9 flex-1"
            />
            <Button type="submit" size="icon" className="h-9 w-9 shrink-0">
                <Send className="h-4 w-4" />
            </Button>
        </form>
    );
}