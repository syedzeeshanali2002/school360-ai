"use client";

import { Building2, UserPlus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { AuthShell } from "@/components/app/auth-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({
    owner_full_name: "",
    email: "",
    phone: "",
    password: "",
    confirm: "",
    tenant_name: "",
    school_name: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function update(key: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (form.password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (form.password !== form.confirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await register({
        owner_full_name: form.owner_full_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || undefined,
        password: form.password,
        tenant_name: form.tenant_name.trim(),
        school_name: form.school_name.trim(),
      });
      toast.success("Your school is ready");
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to create your school. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      title="Create your school"
      subtitle="Set up your workspace in under a minute. No credit card required."
      footer={
        <>
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-brand-600 hover:text-brand-700">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4">
        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="owner_full_name">Your full name</Label>
            <Input
              id="owner_full_name"
              required
              autoComplete="name"
              placeholder="Ananya Sharma"
              value={form.owner_full_name}
              onChange={(event) => update("owner_full_name", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="email">Work email</Label>
            <Input
              id="email"
              type="email"
              required
              autoComplete="email"
              placeholder="owner@school.edu"
              value={form.email}
              onChange={(event) => update("email", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="phone">Phone</Label>
            <Input
              id="phone"
              autoComplete="tel"
              placeholder="+91 98765 43210"
              value={form.phone}
              onChange={(event) => update("phone", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="tenant_name">Organisation name</Label>
            <Input
              id="tenant_name"
              required
              placeholder="Sunrise Education Trust"
              value={form.tenant_name}
              onChange={(event) => update("tenant_name", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="school_name">School name</Label>
            <Input
              id="school_name"
              required
              placeholder="Sunrise Public School"
              value={form.school_name}
              onChange={(event) => update("school_name", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              type="password"
              required
              autoComplete="new-password"
              placeholder="At least 8 characters"
              value={form.password}
              onChange={(event) => update("password", event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="confirm">Confirm password</Label>
            <Input
              id="confirm"
              type="password"
              required
              autoComplete="new-password"
              placeholder="Repeat password"
              value={form.confirm}
              onChange={(event) => update("confirm", event.target.value)}
            />
          </div>
        </div>

        <div className="flex items-start gap-2 rounded-xl bg-slate-50 p-3 text-xs text-slate-500">
          <Building2 className="mt-0.5 h-4 w-4 text-brand-500" />
          We&apos;ll create a default branch, academic year and chart of accounts so you can
          start collecting fees right away.
        </div>

        <Button type="submit" size="lg" className="w-full" disabled={submitting}>
          <UserPlus className="h-4 w-4" />
          {submitting ? "Creating your school…" : "Create school"}
        </Button>
      </form>
    </AuthShell>
  );
}
