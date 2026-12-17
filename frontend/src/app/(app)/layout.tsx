"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Shell } from "@/components/app/shell";
import { Splash } from "@/components/app/splash";
import { WorkspaceProvider } from "@/hooks/use-workspace";
import { useAuth } from "@/lib/auth";

export default function AppLayout({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonymous") router.replace("/login");
  }, [status, router]);

  if (status !== "authenticated") {
    return <Splash label={status === "anonymous" ? "Redirecting to sign in" : "Preparing your workspace"} />;
  }

  return (
    <WorkspaceProvider>
      <Shell>{children}</Shell>
    </WorkspaceProvider>
  );
}
