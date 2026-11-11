"use client";

import React, { useState } from "react";
import { Save } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

export function SettingsForm() {
    const [workspaceName, setWorkspaceName] = useState("Acme Corp Support");
    const [supportEmail, setSupportEmail] = useState("support@acmeworks.io");
    const [saved, setSaved] = useState(false);

    const handleSave = (e: React.FormEvent) => {
        e.preventDefault();
        setSaved(true);
        setTimeout(() => setSaved(false), 2000);
    };

    return (
        <Card className="shadow-xs">
            <CardHeader>
                <CardTitle className="text-lg">Workspace Settings</CardTitle>
                <CardDescription>Configure general metadata and routing for your tenant.</CardDescription>
            </CardHeader>
            <CardContent>
                <form onSubmit={handleSave} className="space-y-4">
                    <div className="space-y-1.5">
                        <label className="text-xs font-medium text-foreground">Workspace Name</label>
                        <Input
                            value={workspaceName}
                            onChange={(e) => setWorkspaceName(e.target.value)}
                            className="text-xs h-9"
                        />
                    </div>

                    <div className="space-y-1.5">
                        <label className="text-xs font-medium text-foreground">Support Contact Email</label>
                        <Input
                            value={supportEmail}
                            onChange={(e) => setSupportEmail(e.target.value)}
                            className="text-xs h-9"
                        />
                    </div>

                    <div className="flex items-center justify-between pt-2">
                        {saved && (
                            <Badge className="bg-emerald-600 text-white text-[10px]">Changes saved successfully!</Badge>
                        )}
                        <div className="ml-auto">
                            <Button type="submit" size="sm" className="h-9 gap-1.5 px-4 text-xs">
                                <Save className="h-3.5 w-3.5" /> Save Changes
                            </Button>
                        </div>
                    </div>
                </form>
            </CardContent>
        </Card>
    );
}