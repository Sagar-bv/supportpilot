import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Bot, ArrowRight, ShieldCheck, Zap, Sparkles } from "lucide-react";

export default function LandingPage() {
    return (
        <div className="flex min-h-screen flex-col bg-background text-foreground">
            <header className="sticky top-0 z-50 flex h-16 items-center justify-between border-b bg-background/95 px-6 backdrop-blur">
                <div className="flex items-center gap-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground font-bold">
                        SP
                    </div>
                    <span className="font-bold tracking-tight text-lg">SupportPilot</span>
                </div>
                <div className="flex items-center gap-4">
                    <Link href="/auth/login">
                        <Button variant="ghost" size="sm">
                            Sign In
                        </Button>
                    </Link>
                    <Link href="/auth/register">
                        <Button size="sm">Get Started</Button>
                    </Link>
                </div>
            </header>

            <main className="flex-1 flex flex-col items-center justify-center px-6 py-20 text-center">
                <div className="inline-flex items-center gap-2 rounded-full border bg-muted/40 px-3 py-1 text-xs font-medium mb-6">
                    <Sparkles className="h-3.5 w-3.5 text-primary" />
                    <span>Multi-Tenant Autonomous Support Agent</span>
                </div>

                <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight max-w-3xl mb-6">
                    Next-Generation AI Customer Support Infrastructure
                </h1>

                <p className="text-lg text-muted-foreground max-w-xl mb-8">
                    Empower your support team with real-time RAG retrieval, automated ticket triage, and seamless multi-tenant isolation.
                </p>

                <div className="flex items-center gap-4">
                    <Link href="/dashboard">
                        <Button size="lg" className="gap-2">
                            Open Dashboard <ArrowRight className="h-4 w-4" />
                        </Button>
                    </Link>
                    <Link href="/auth/login">
                        <Button size="lg" variant="outline">
                            Agent Portal
                        </Button>
                    </Link>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-8 mt-20 max-w-4xl w-full text-left">
                    <div className="border rounded-xl p-6 bg-muted/20">
                        <Bot className="h-6 w-6 text-primary mb-3" />
                        <h3 className="font-semibold mb-1">Autonomous RAG</h3>
                        <p className="text-sm text-muted-foreground">
                            Instant answers backed by real-time vector embeddings and verified source citations.
                        </p>
                    </div>
                    <div className="border rounded-xl p-6 bg-muted/20">
                        <Zap className="h-6 w-6 text-primary mb-3" />
                        <h3 className="font-semibold mb-1">Real-Time SSE</h3>
                        <p className="text-sm text-muted-foreground">
                            Lightning-fast streaming token responses for smooth live chat interactions.
                        </p>
                    </div>
                    <div className="border rounded-xl p-6 bg-muted/20">
                        <ShieldCheck className="h-6 w-6 text-primary mb-3" />
                        <h3 className="font-semibold mb-1">Multi-Tenant Security</h3>
                        <p className="text-sm text-muted-foreground">
                            Strict tenant isolation, API key management, and robust RBAC controls.
                        </p>
                    </div>
                </div>
            </main>

            <footer className="border-t py-6 text-center text-xs text-muted-foreground">
                &copy; {new Date().getFullYear()} SupportPilot Inc. All rights reserved.
            </footer>
        </div>
    );
}