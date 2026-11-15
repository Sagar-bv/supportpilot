
"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Search, Users, Plus, RefreshCw, Mail, CalendarDays } from "lucide-react";

import { apiClient } from "@/lib/api-client";
import type { Customer, CustomerCreateRequest } from "@/types/api";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

function formatDate(value: string) {
    return new Date(value).toLocaleDateString();
}

export default function CustomersPage() {
    const [customers, setCustomers] = useState<Customer[]>([]);
    const [search, setSearch] = useState("");
    const [showForm, setShowForm] = useState(false);
    const [name, setName] = useState("");
    const [email, setEmail] = useState("");
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");

    const loadCustomers = useCallback(async () => {
        try {
            setLoading(true);
            setError("");

            const data = await apiClient<Customer[]>("/api/v1/customers", {
                cache: "no-store",
            });

            setCustomers(data);
        } catch (err) {
            setError(
                err instanceof Error ? err.message : "Unable to load customers."
            );
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void loadCustomers();
    }, [loadCustomers]);

    const filteredCustomers = useMemo(() => {
        const query = search.trim().toLowerCase();

        if (!query) return customers;

        return customers.filter(
            (customer) =>
                customer.name.toLowerCase().includes(query) ||
                customer.email.toLowerCase().includes(query) ||
                String(customer.id).includes(query)
        );
    }, [customers, search]);

    async function handleCreateCustomer(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();

        const payload: CustomerCreateRequest = {
            name: name.trim(),
            email: email.trim().toLowerCase(),
        };

        if (!payload.name || !payload.email) {
            setError("Enter both customer name and email.");
            return;
        }

        try {
            setSaving(true);
            setError("");
            setSuccess("");

            await apiClient<Customer>("/api/v1/customers", {
                method: "POST",
                body: JSON.stringify(payload),
            });

            setName("");
            setEmail("");
            setShowForm(false);
            setSuccess("Customer created successfully.");

            await loadCustomers();
        } catch (err) {
            setError(
                err instanceof Error ? err.message : "Unable to create customer."
            );
        } finally {
            setSaving(false);
        }
    }

    return (
        <div className="space-y-6">
            <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                    <h1 className="text-2xl font-bold tracking-tight">Customers</h1>
                    <p className="text-sm text-muted-foreground">
                        Manage your organization&apos;s customers and contact information.
                    </p>
                </div>

                <div className="flex gap-2">
                    <Button
                        variant="outline"
                        onClick={() => void loadCustomers()}
                        disabled={loading}
                    >
                        <RefreshCw className="mr-2 h-4 w-4" />
                        Refresh
                    </Button>

                    <Button
                        onClick={() => {
                            setError("");
                            setSuccess("");
                            setShowForm((current) => !current);
                        }}
                    >
                        <Plus className="mr-2 h-4 w-4" />
                        Add Customer
                    </Button>
                </div>
            </div>

            {error && (
                <div role="alert" className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
                    {error}
                </div>
            )}

            {success && (
                <div role="status" className="rounded-md border border-green-200 bg-green-50 p-3 text-sm text-green-800">
                    {success}
                </div>
            )}

            {showForm && (
                <Card>
                    <CardHeader>
                        <CardTitle>Add New Customer</CardTitle>
                        <CardDescription>
                            Enter the customer&apos;s name and email address.
                        </CardDescription>
                    </CardHeader>

                    <CardContent>
                        <form onSubmit={handleCreateCustomer} className="space-y-4">
                            <div className="grid gap-4 sm:grid-cols-2">
                                <div className="space-y-2">
                                    <label htmlFor="customer-name" className="text-sm font-medium">
                                        Customer Name
                                    </label>
                                    <Input
                                        id="customer-name"
                                        value={name}
                                        onChange={(event) => setName(event.target.value)}
                                        placeholder="e.g. Acme Technologies"
                                        maxLength={150}
                                        required
                                    />
                                </div>

                                <div className="space-y-2">
                                    <label htmlFor="customer-email" className="text-sm font-medium">
                                        Email Address
                                    </label>
                                    <Input
                                        id="customer-email"
                                        type="email"
                                        value={email}
                                        onChange={(event) => setEmail(event.target.value)}
                                        placeholder="customer@example.com"
                                        maxLength={255}
                                        required
                                    />
                                </div>
                            </div>

                            <div className="flex justify-end gap-2">
                                <Button
                                    type="button"
                                    variant="outline"
                                    disabled={saving}
                                    onClick={() => setShowForm(false)}
                                >
                                    Cancel
                                </Button>

                                <Button type="submit" disabled={saving}>
                                    {saving ? "Creating..." : "Create Customer"}
                                </Button>
                            </div>
                        </form>
                    </CardContent>
                </Card>
            )}

            <Card>
                <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                        <CardTitle className="flex items-center gap-2">
                            <Users className="h-5 w-5" />
                            Customer Directory
                        </CardTitle>
                        <CardDescription>
                            {customers.length} customers in your workspace.
                        </CardDescription>
                    </div>

                    <div className="relative w-full sm:w-64">
                        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                        <Input
                            value={search}
                            onChange={(event) => setSearch(event.target.value)}
                            placeholder="Search customers..."
                            className="pl-9"
                        />
                    </div>
                </CardHeader>

                <CardContent>
                    {loading ? (
                        <p className="py-8 text-center text-sm text-muted-foreground">
                            Loading customers...
                        </p>
                    ) : filteredCustomers.length === 0 ? (
                        <div className="py-10 text-center">
                            <Users className="mx-auto mb-3 h-9 w-9 text-muted-foreground" />
                            <p className="font-medium">No customers found</p>
                            <p className="mt-1 text-sm text-muted-foreground">
                                {search ? "Try another search." : "Add your first customer to get started."}
                            </p>
                        </div>
                    ) : (
                        <div className="divide-y">
                            {filteredCustomers.map((customer) => (
                                <div
                                    key={customer.id}
                                    className="flex flex-col justify-between gap-3 py-4 sm:flex-row sm:items-center"
                                >
                                    <div className="flex min-w-0 items-center gap-3">
                                        <div className="rounded-lg bg-primary/10 p-3 text-primary">
                                            <Users className="h-5 w-5" />
                                        </div>

                                        <div className="min-w-0">
                                            <p className="font-semibold text-sm">
                                                {customer.name}
                                            </p>
                                            <p className="flex items-center gap-1 text-sm text-muted-foreground">
                                                <Mail className="h-3.5 w-3.5" />
                                                {customer.email}
                                            </p>
                                        </div>
                                    </div>

                                    <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                                        <Badge variant="outline">
                                            Customer #{customer.id}
                                        </Badge>
                                        <span className="flex items-center gap-1">
                                            <CalendarDays className="h-3.5 w-3.5" />
                                            {formatDate(customer.created_at)}
                                        </span>
                                    </div>
                                </div>
                            ))}
                        </div>
                    )}
                </CardContent>
            </Card>
        </div>
    );
}
