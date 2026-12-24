"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Splash } from "@/components/app/splash";
import { useAuth } from "@/lib/auth";

export default function AuthLayout({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "authenticated") router.replace("/dashboard");
  }, [status, router]);

  if (status === "loading") return <Splash label="Checking your session" />;
  if (status === "authenticated") return <Splash label="Taking you to your dashboard" />;

  return <>{children}</>;
}
