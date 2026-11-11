"use client";

import React, { useState } from "react";
import { Upload, FileUp, CheckCircle, AlertCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

interface DocumentUploadProps {
    onUploadComplete?: (file: File) => void;
}

export function DocumentUpload({ onUploadComplete }: DocumentUploadProps) {
    const [isDragging, setIsDragging] = useState(false);
    const [uploading, setUploading] = useState(false);

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(true);
    };

    const handleDragLeave = () => {
        setIsDragging(false);
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        setIsDragging(false);
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            handleFile(e.dataTransfer.files[0]);
        }
    };

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            handleFile(e.target.files[0]);
        }
    };

    const handleFile = (file: File) => {
        setUploading(true);
        setTimeout(() => {
            setUploading(false);
            if (onUploadComplete) onUploadComplete(file);
        }, 1500);
    };

    return (
        <Card className={`border-2 border-dashed transition-colors shadow-none ${isDragging ? "border-primary bg-primary/5" : "border-muted-foreground/20 hover:border-muted-foreground/40"}`}>
            <CardContent
                className="flex flex-col items-center justify-center py-10 px-6 text-center cursor-pointer"
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
            >
                <div className="h-12 w-12 rounded-full bg-primary/10 text-primary flex items-center justify-center mb-3">
                    <Upload className="h-6 w-6" />
                </div>
                <h3 className="text-sm font-semibold mb-1">Click to upload or drag and drop</h3>
                <p className="text-xs text-muted-foreground mb-4">PDF, TXT, Markdown or DOCX (Max size: 25MB)</p>

                <label className="cursor-pointer">
                    <Button variant="outline" size="sm" className="text-xs pointer-events-none gap-1.5">
                        <FileUp className="h-3.5 w-3.5" /> {uploading ? "Uploading & Embedding..." : "Browse Files"}
                    </Button>
                    <input type="file" className="hidden" accept=".pdf,.txt,.md,.docx" onChange={handleFileChange} />
                </label>
            </CardContent>
        </Card>
    );
}