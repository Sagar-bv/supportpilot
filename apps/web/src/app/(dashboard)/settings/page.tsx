"use client";

import React, { useState } from "react";
import { Settings, Key, Shield, Globe, Copy, Check } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function SettingsPage() {
    const [apiKey, setApiKey] = useState("sp_live_9f8a3d2e1b4c5a678901234567890abc");
    const [copied, setCopied] = useState(false);

    const handleCopy = () => {
        navigator.clipboard.writeText(apiKey);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-bold tracking-tight">Workspace Settings</h1>
                <p className="text-sm text-muted-foreground">
                    Manage API keys, widget deployment scripts, and tenant security parameters.
                </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* API Key Configuration */}
                <Card className="shadow-xs">
                    <CardHeader>
                        <CardTitle className="text-lg flex items-center gap-2">
                            <Key className="h-4 w-4 text-primary" /> API Key Management
                        </CardTitle>
                        <CardDescription>Use this key to authenticate server-side requests and widget integrations.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        <div className="space-y-2">
                            <label className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                                Production Secret Key
                            </label>
                            <div className="flex gap-2">
                                <Input value={apiKey} readOnly className="font-mono text-xs" type="password" />
                                <Button size="sm" variant="outline" onClick={handleCopy} className="gap-1.5 min-w-[90px]">
                                    {copied ? (
                                        <>
                                            <Check className="h-3.5 w-3.5 text-emerald-600" /> Copied
                                        </>
                                    ) : (
                                        <>
                                            <Copy className="h-3.5 w-3.5" /> Copy
                                        </>
                                    )}
                                </Button>
                            </div>
                        </div>
                    </CardContent>
                </Card>

                {/* Embed Widget Snippet */}
                <Card className="shadow-xs">
                    <CardHeader>
                        <CardTitle className="text-lg flex items-center gap-2">
                            <Globe className="h-4 w-4 text-primary" /> Chat Widget Installation
                        </CardTitle>
                        <CardDescription>Embed this script into your web application HTML head.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        <div className="bg-muted p-3 rounded-lg border font-mono text-[11px] text-muted-foreground overflow-x-auto">
                            {`<script>
  window.SupportPilotConfig = {
    tenantId: "acme-corp",
    scriptUrl: "https://supportpilot.io/widget.js"
  };
</script>
<script src="https://supportpilot.io/widget-loader.js" async></script>`}
                        </div>
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}