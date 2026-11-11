
"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
    FileText,
    Trash2,
    Search,
    CheckCircle2,
    Database,
    Plus,
    RefreshCw,
    BookOpen,
} from "lucide-react";

import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
    CardDescription,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { DocumentUpload } from "@/components/knowledge-base/document-upload";

interface KnowledgeArticle {
    id: number;
    tenant_id: number;
    title: string;
    content: string;
    is_published: boolean;
    created_at: string;
    updated_at: string;
}

const API_URL =
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    "http://localhost:8000/api/v1";

const TENANT_ID = 1;

function formatDate(value: string) {
    return new Date(value).toLocaleString();
}

export default function KnowledgeBasePage() {
    const [articles, setArticles] = useState<KnowledgeArticle[]>([]);
    const [search, setSearch] = useState("");

    const [showCreateForm, setShowCreateForm] = useState(false);
    const [title, setTitle] = useState("");
    const [content, setContent] = useState("");
    const [publishOnCreate, setPublishOnCreate] = useState(false);

    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [updatingId, setUpdatingId] = useState<number | null>(null);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const loadArticles = useCallback(async () => {
        try {
            setLoading(true);
            setError("");

            const response = await fetch(
                `${API_URL}/knowledge-base?tenant_id=${TENANT_ID}`,
                { cache: "no-store" }
            );

            if (!response.ok) {
                throw new Error(
                    `Unable to load articles (${response.status}).`
                );
            }

            const data: KnowledgeArticle[] = await response.json();
            setArticles(data);
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to load knowledge articles."
            );
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void loadArticles();
    }, [loadArticles]);

    const filteredArticles = useMemo(() => {
        const query = search.trim().toLowerCase();

        if (!query) return articles;

        return articles.filter(
            (article) =>
                article.title.toLowerCase().includes(query) ||
                article.content.toLowerCase().includes(query)
        );
    }, [articles, search]);

    async function createArticle(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();

        if (!title.trim() || !content.trim()) {
            setError("Please enter both a title and article content.");
            return;
        }

        try {
            setSaving(true);
            setError("");
            setSuccess("");

            const response = await fetch(`${API_URL}/knowledge-base`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    tenant_id: TENANT_ID,
                    title: title.trim(),
                    content: content.trim(),
                    is_published: publishOnCreate,
                }),
            });

            const result = await response.json().catch(() => null);

            if (!response.ok) {
                throw new Error(
                    typeof result?.detail === "string"
                        ? result.detail
                        : `Unable to create article (${response.status}).`
                );
            }

            setTitle("");
            setContent("");
            setPublishOnCreate(false);
            setShowCreateForm(false);
            setSuccess("Knowledge article created successfully.");

            await loadArticles();
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to create the article."
            );
        } finally {
            setSaving(false);
        }
    }

    async function togglePublished(article: KnowledgeArticle) {
        try {
            setUpdatingId(article.id);
            setError("");
            setSuccess("");

            const response = await fetch(
                `${API_URL}/knowledge-base/${article.id}?tenant_id=${TENANT_ID}`,
                {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json",
                    },
                    body: JSON.stringify({
                        is_published: !article.is_published,
                    }),
                }
            );

            const result = await response.json().catch(() => null);

            if (!response.ok) {
                throw new Error(
                    typeof result?.detail === "string"
                        ? result.detail
                        : `Unable to update article (${response.status}).`
                );
            }

            const updatedArticle: KnowledgeArticle = result;

            setArticles((previous) =>
                previous.map((item) =>
                    item.id === updatedArticle.id ? updatedArticle : item
                )
            );

            setSuccess(
                updatedArticle.is_published
                    ? "Article published successfully."
                    : "Article moved to draft successfully."
            );
        } catch (err) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to update the article."
            );
        } finally {
            setUpdatingId(null);
        }
    }

    const handleUploadComplete = (_file: File) => {
        setSuccess(
            "File upload completed. Article storage and RAG indexing for uploaded files will be connected separately."
        );
    };

    return (
        <div className="space-y-6">
            <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight">
                        Knowledge Base &amp; RAG
                    </h1>
                    <p className="mt-1 text-sm text-muted-foreground">
                        Manage support articles and prepare your knowledge
                        sources for AI-powered retrieval.
                    </p>
                </div>

                <div className="flex flex-wrap gap-2">
                    <Button
                        variant="outline"
                        onClick={() => void loadArticles()}
                        disabled={loading}
                    >
                        <RefreshCw className="mr-2 h-4 w-4" />
                        Refresh
                    </Button>

                    <Button onClick={() => setShowCreateForm((value) => !value)}>
                        <Plus className="mr-2 h-4 w-4" />
                        Add Article
                    </Button>
                </div>
            </div>

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                <div className="space-y-4 lg:col-span-1">
                    <DocumentUpload onUploadComplete={handleUploadComplete} />

                    <Card>
                        <CardHeader>
                            <CardTitle className="flex items-center gap-2 text-base">
                                <Database className="h-4 w-4" />
                                Knowledge Statistics
                            </CardTitle>
                            <CardDescription>
                                Articles stored for this tenant.
                            </CardDescription>
                        </CardHeader>

                        <CardContent className="space-y-3">
                            <div className="flex items-center justify-between">
                                <span className="text-sm text-muted-foreground">
                                    Total articles
                                </span>
                                <span className="font-semibold">
                                    {articles.length}
                                </span>
                            </div>

                            <div className="flex items-center justify-between">
                                <span className="text-sm text-muted-foreground">
                                    Published
                                </span>
                                <span className="font-semibold">
                                    {articles.filter((a) => a.is_published).length}
                                </span>
                            </div>

                            <div className="flex items-center justify-between">
                                <span className="text-sm text-muted-foreground">
                                    Drafts
                                </span>
                                <span className="font-semibold">
                                    {articles.filter((a) => !a.is_published).length}
                                </span>
                            </div>
                        </CardContent>
                    </Card>
                </div>

                <div className="space-y-4 lg:col-span-2">
                    {showCreateForm && (
                        <Card>
                            <CardHeader>
                                <CardTitle>Create Knowledge Article</CardTitle>
                                <CardDescription>
                                    Add a support guide, troubleshooting
                                    instruction, or frequently asked question.
                                </CardDescription>
                            </CardHeader>

                            <CardContent>
                                <form
                                    onSubmit={createArticle}
                                    className="space-y-4"
                                >
                                    <div className="space-y-2">
                                        <label
                                            htmlFor="article-title"
                                            className="text-sm font-medium"
                                        >
                                            Article title
                                        </label>

                                        <Input
                                            id="article-title"
                                            value={title}
                                            onChange={(event) =>
                                                setTitle(event.target.value)
                                            }
                                            placeholder="e.g. How to Reset a Password"
                                            maxLength={255}
                                            required
                                        />
                                    </div>

                                    <div className="space-y-2">
                                        <label
                                            htmlFor="article-content"
                                            className="text-sm font-medium"
                                        >
                                            Article content
                                        </label>

                                        <textarea
                                            id="article-content"
                                            value={content}
                                            onChange={(event) =>
                                                setContent(event.target.value)
                                            }
                                            placeholder="Write the instructions or support information..."
                                            rows={8}
                                            required
                                            className="w-full rounded-md border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-ring"
                                        />
                                    </div>

                                    <label className="flex items-center gap-2 text-sm">
                                        <input
                                            type="checkbox"
                                            checked={publishOnCreate}
                                            onChange={(event) =>
                                                setPublishOnCreate(
                                                    event.target.checked
                                                )
                                            }
                                            className="h-4 w-4"
                                        />
                                        Publish this article immediately
                                    </label>

                                    <div className="flex flex-wrap gap-2">
                                        <Button type="submit" disabled={saving}>
                                            {saving
                                                ? "Saving..."
                                                : "Save Article"}
                                        </Button>

                                        <Button
                                            type="button"
                                            variant="outline"
                                            onClick={() =>
                                                setShowCreateForm(false)
                                            }
                                            disabled={saving}
                                        >
                                            Cancel
                                        </Button>
                                    </div>
                                </form>
                            </CardContent>
                        </Card>
                    )}

                    <Card className="shadow-sm">
                        <CardHeader className="flex flex-col justify-between gap-4 pb-4 sm:flex-row sm:items-center">
                            <div>
                                <CardTitle className="flex items-center gap-2 text-lg">
                                    <BookOpen className="h-5 w-5" />
                                    Knowledge Articles
                                </CardTitle>
                                <CardDescription>
                                    Articles loaded from your SupportPilot API.
                                </CardDescription>
                            </div>

                            <div className="relative w-full sm:w-56">
                                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                                <Input
                                    value={search}
                                    onChange={(event) =>
                                        setSearch(event.target.value)
                                    }
                                    placeholder="Search articles..."
                                    className="h-9 pl-8 text-sm"
                                />
                            </div>
                        </CardHeader>

                        <CardContent className="space-y-4">
                            {error && (
                                <div
                                    role="alert"
                                    className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive"
                                >
                                    {error}
                                </div>
                            )}

                            {success && (
                                <div
                                    role="status"
                                    className="rounded-md border border-green-200 bg-green-50 p-3 text-sm text-green-800"
                                >
                                    {success}
                                </div>
                            )}

                            {loading ? (
                                <p className="py-8 text-center text-sm text-muted-foreground">
                                    Loading knowledge articles...
                                </p>
                            ) : filteredArticles.length === 0 ? (
                                <div className="py-10 text-center">
                                    <FileText className="mx-auto mb-3 h-9 w-9 text-muted-foreground" />

                                    <p className="font-medium">
                                        {search
                                            ? "No matching articles"
                                            : "No knowledge articles yet"}
                                    </p>

                                    <p className="mt-1 text-sm text-muted-foreground">
                                        {search
                                            ? "Try another search term."
                                            : "Create your first article to get started."}
                                    </p>
                                </div>
                            ) : (
                                <div className="divide-y">
                                    {filteredArticles.map((article) => (
                                        <div
                                            key={article.id}
                                            className="flex flex-col justify-between gap-4 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-start"
                                        >
                                            <div className="flex min-w-0 items-start gap-3">
                                                <div className="mt-0.5 rounded-lg bg-primary/10 p-2 text-primary">
                                                    <FileText className="h-4 w-4" />
                                                </div>

                                                <div className="min-w-0 flex-1 space-y-2">
                                                    <p className="break-words text-sm font-semibold">
                                                        {article.title}
                                                    </p>

                                                    <p className="line-clamp-3 whitespace-pre-wrap text-sm text-muted-foreground">
                                                        {article.content}
                                                    </p>

                                                    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                                                        <span>
                                                            Article #{article.id}
                                                        </span>
                                                        <span>•</span>
                                                        <span>
                                                            Updated{" "}
                                                            {formatDate(
                                                                article.updated_at
                                                            )}
                                                        </span>
                                                    </div>
                                                </div>
                                            </div>

                                            <div className="flex shrink-0 items-center gap-2 sm:flex-col sm:items-end">
                                                <Badge
                                                    variant={
                                                        article.is_published
                                                            ? "secondary"
                                                            : "outline"
                                                    }
                                                    className="gap-1"
                                                >
                                                    <CheckCircle2
                                                        className={`h-3 w-3 ${article.is_published
                                                                ? "text-emerald-600"
                                                                : "text-muted-foreground"
                                                            }`}
                                                    />
                                                    {article.is_published
                                                        ? "Published"
                                                        : "Draft"}
                                                </Badge>

                                                <Button
                                                    variant="outline"
                                                    size="sm"
                                                    onClick={() =>
                                                        void togglePublished(
                                                            article
                                                        )
                                                    }
                                                    disabled={
                                                        updatingId === article.id
                                                    }
                                                >
                                                    {updatingId === article.id
                                                        ? "Updating..."
                                                        : article.is_published
                                                            ? "Unpublish"
                                                            : "Publish"}
                                                </Button>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </CardContent>
                    </Card>

                    <div className="flex items-start gap-2 rounded-lg border p-3 text-sm text-muted-foreground">
                        <Trash2 className="mt-0.5 h-4 w-4 shrink-0" />
                        Article deletion and vector-index management are not
                        enabled yet. We will implement them with the RAG
                        ingestion pipeline.
                    </div>
                </div>
            </div>
        </div>
    );
}
