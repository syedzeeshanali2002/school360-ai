import { GraduationCap } from "lucide-react";

export function Splash({ label = "Preparing your workspace" }: { label?: string }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-slate-50">
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-600 text-white shadow-lg shadow-brand-600/30">
        <GraduationCap className="h-7 w-7" />
      </div>
      <div className="flex items-center gap-2 text-sm text-slate-500">
        <span className="h-2 w-2 animate-ping rounded-full bg-brand-500" />
        {label}
      </div>
    </div>
  );
}
