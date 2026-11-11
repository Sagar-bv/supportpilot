"use client";

import React from "react";
import { Users, UserPlus, Shield, Trash2 } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function TeamSettings() {
    const members = [
        { id: "1", name: "Sarah Connor", email: "sarah.connor@acme.com", role: "Admin" },
        { id: "2", name: "Alex Morgan", email: "alex.morgan@acme.com", role: "Agent" },
        { id: "3", name: "John Doe", email: "john.doe@acme.com", role: "Viewer" },
    ];

    return (
        <Card className="shadow-xs">
            <CardHeader className="flex flex-row items-center justify-between">
                <div>
                    <CardTitle className="text-lg">Team Members & Roles</CardTitle>
                    <CardDescription>Manage workspace collaborators and access permissions.</CardDescription>
                </div>
                <Button size="sm" className="text-xs gap-1.5 h-8">
                    <UserPlus className="h-3.5 w-3.5" /> Invite Member
                </Button>
            </CardHeader>
            <CardContent className="space-y-3">
                {members.map((m) => (
                    <div key={m.id} className="flex items-center justify-between p-3 border rounded-lg bg-muted/20">
                        <div className="flex items-center gap-3">
                            <div className="h-8 w-8 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-xs">
                                {m.name.split(" ").map((n) => n[0]).join("")}
                            </div>
                            <div className="space-y-0.5">
                                <div className="text-xs font-semibold text-foreground flex items-center gap-2">
                                    {m.name}
                                    <Badge variant="outline" className="text-[10px] font-normal py-0">
                                        {m.role}
                                    </Badge>
                                </div>
                                <p className="text-[11px] text-muted-foreground">{m.email}</p>
                            </div>
                        </div>
                        <Button variant="ghost" size="icon" className="h-8 w-8 text-muted-foreground hover:text-destructive">
                            <Trash2 className="h-4 w-4" />
                        </Button>
                    </div>
                ))}
            </CardContent>
        </Card>
    );
}