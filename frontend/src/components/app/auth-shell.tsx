import {
  BadgeCheck,
  GraduationCap,
  LineChart,
  MessageCircle,
  Sparkles,
} from "lucide-react";
import type { ReactNode } from "react";

const highlights = [
  { icon: LineChart, title: "Real-time fee ledger", text: "Collections, dues and surpluses in one view." },
  { icon: MessageCircle, title: "WhatsApp reminders", text: "Automated, polite follow-ups that get paid." },
  { icon: Sparkles, title: "AI finance copilot", text: "Ask questions, get grounded answers from your books." },
];

export function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}) {
  return (
    <div className="min-h-screen bg-slate-50 lg:grid lg:grid-cols-[1.05fr_1fr]">
      <div className="auth-gradient relative hidden flex-col justify-between overflow-hidden p-10 text-white lg:flex xl:p-14">
        <div className="grid-noise absolute inset-0 opacity-40" />
        <div className="relative">
          <div className="flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white/15 backdrop-blur">
              <GraduationCap className="h-6 w-6" />
            </span>
            <div>
              <p className="text-base font-bold tracking-tight">School360 AI</p>
              <p className="text-xs font-medium uppercase tracking-[0.2em] text-indigo-200">
                Finance operating system
              </p>
            </div>
          </div>

          <div className="mt-16 max-w-lg">
            <h2 className="text-4xl font-bold leading-tight tracking-tight xl:text-5xl">
              Run your school&apos;s finances with quiet confidence.
            </h2>
            <p className="mt-5 text-base leading-relaxed text-indigo-100">
              One workspace for fees, payments, expenses and parent communication —
              powered by AI that understands your books.
            </p>
          </div>

          <div className="mt-12 space-y-4">
            {highlights.map((item) => (
              <div
                key={item.title}
                className="flex items-start gap-3 rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur"
              >
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/10">
                  <item.icon className="h-4 w-4" />
                </span>
                <div>
                  <p className="text-sm font-semibold">{item.title}</p>
                  <p className="text-sm text-indigo-100/80">{item.text}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="relative flex items-center gap-2 text-xs text-indigo-200">
          <BadgeCheck className="h-4 w-4" />
          Bank-grade security · Multi-tenant by design
        </div>
      </div>

      <div className="flex min-h-screen items-center justify-center px-5 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-600 text-white">
              <GraduationCap className="h-5 w-5" />
            </span>
            <span className="text-base font-bold text-slate-900">School360 AI</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h1>
          <p className="mt-1.5 text-sm text-slate-500">{subtitle}</p>
          <div className="mt-8">{children}</div>
          <div className="mt-6 text-sm text-slate-500">{footer}</div>
        </div>
      </div>
    </div>
  );
}
