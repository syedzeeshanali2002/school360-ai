import {
  ArrowRight,
  ArrowUpRight,
  BadgeCheck,
  Banknote,
  Building2,
  CalendarCheck2,
  Check,
  CircleDollarSign,
  CreditCard,
  Database,
  FileSpreadsheet,
  GraduationCap,
  Landmark,
  Layers,
  LockKeyhole,
  Megaphone,
  MessageCircle,
  ReceiptText,
  ShieldCheck,
  Sparkles,
  Users,
  Wallet,
} from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";

const navigation = [
  { href: "#features", label: "Features" },
  { href: "#workflow", label: "How it works" },
  { href: "#security", label: "Security" },
  { href: "#integrations", label: "Integrations" },
];

const audiences = [
  { icon: GraduationCap, title: "Independent schools", text: "One clean ledger for every class and term." },
  { icon: Building2, title: "Multi-branch trusts", text: "Branch, academic-year and role scoping built in." },
  { icon: Landmark, title: "Finance teams", text: "Expenses, journal entries and operating surplus." },
  { icon: Users, title: "Admissions teams", text: "Student records, guardians and campaign approvals." },
];

const features = [
  {
    icon: Users,
    title: "Students & guardians",
    text: "Admission numbers, class placement, status tracking and a per-student ledger that follows every fee and receipt.",
    tone: "bg-brand-50 text-brand-600",
  },
  {
    icon: ReceiptText,
    title: "Fee structures & installments",
    text: "Fee components, installment plans and immutable snapshots so historical invoices never shift after an edit.",
    tone: "bg-sky-50 text-sky-600",
  },
  {
    icon: CreditCard,
    title: "Payments & PDF receipts",
    text: "Record payments, allocate oldest-first or to specific installments, issue receipts and reconcile Razorpay webhooks.",
    tone: "bg-emerald-50 text-emerald-600",
  },
  {
    icon: MessageCircle,
    title: "WhatsApp reminders",
    text: "Template-based rules, scheduled queues and delivery logs for polite follow-ups on due and overdue installments.",
    tone: "bg-amber-50 text-amber-600",
  },
  {
    icon: Sparkles,
    title: "AI financial assistant",
    text: "Ask plain-English questions and get grounded answers from authorized analytics — never unrestricted SQL.",
    tone: "bg-violet-50 text-violet-600",
  },
  {
    icon: FileSpreadsheet,
    title: "Accounting & exports",
    text: "Income and expense categories, other revenue, journal entries, operating surplus and CSV/XLSX/PDF reports.",
    tone: "bg-rose-50 text-rose-600",
  },
  {
    icon: Megaphone,
    title: "AI marketing studio",
    text: "Draft campaign copy and posters for admissions, with mandatory human approval before anything is published.",
    tone: "bg-fuchsia-50 text-fuchsia-600",
  },
  {
    icon: Layers,
    title: "Multi-tenant workspaces",
    text: "Isolated school, branch and academic-year data with server-side tenant scope and role-based permissions.",
    tone: "bg-teal-50 text-teal-600",
  },
];

const steps = [
  {
    number: "01",
    icon: GraduationCap,
    title: "Set up your workspace",
    text: "Create your school, branches, academic year, classes and roles. Add students and guardians in minutes.",
  },
  {
    number: "02",
    icon: Banknote,
    title: "Assign fees & collect",
    text: "Build fee structures and installment plans, record payments or accept Razorpay, and generate PDF receipts.",
  },
  {
    number: "03",
    icon: Sparkles,
    title: "Follow up & decide",
    text: "Let WhatsApp reminders chase dues, then ask the AI assistant what the numbers mean for your school.",
  },
];

const safeguards = [
  {
    icon: LockKeyhole,
    title: "Short-lived sessions",
    text: "In-memory access JWTs with rotating, SHA-256 hashed refresh tokens in HttpOnly cookies.",
  },
  {
    icon: ShieldCheck,
    title: "Tenant isolation by default",
    text: "Every request enforces tenant scope and permissions server-side, including for super admins.",
  },
  {
    icon: Database,
    title: "Exact money, immutable history",
    text: "Decimal values in NUMERIC(14,2) columns and frozen fee-structure snapshots for past invoices.",
  },
  {
    icon: BadgeCheck,
    title: "Verified integrations",
    text: "Signed WhatsApp and Razorpay webhooks, with unsigned deliveries rejected outside mock mode.",
  },
];

const integrations = [
  "Meta WhatsApp Cloud API",
  "Razorpay",
  "OpenAI",
  "SMTP",
  "S3 / local storage",
  "PostgreSQL 16",
  "Redis 7",
  "Celery",
  "FastAPI",
  "Next.js 16",
];

const chartBars = [42, 58, 51, 68, 62, 79, 72, 88, 81, 94, 86, 100];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/85 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-5 sm:px-8">
          <Link href="/" className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-600 text-white shadow-lg shadow-brand-600/25">
              <GraduationCap className="h-5 w-5" />
            </span>
            <span>
              <span className="block text-sm font-bold tracking-tight text-slate-900">
                School360 AI
              </span>
              <span className="block text-[10px] font-semibold uppercase tracking-[0.2em] text-brand-600">
                Finance OS
              </span>
            </span>
          </Link>

          <nav className="hidden items-center gap-7 md:flex" aria-label="Main navigation">
            {navigation.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="text-sm font-medium text-slate-600 transition hover:text-brand-600"
              >
                {item.label}
              </a>
            ))}
          </nav>

          <div className="flex items-center gap-2 sm:gap-3">
            <Link href="/login" className="hidden sm:block">
              <Button variant="ghost">Sign in</Button>
            </Link>
            <Link href="/register">
              <Button size="sm" className="sm:h-10 sm:px-4">
                Create your school <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      <main>
        <section className="auth-gradient relative overflow-hidden">
          <div className="grid-noise absolute inset-0 opacity-45" />
          <div className="relative mx-auto grid max-w-7xl items-center gap-14 px-5 py-16 sm:px-8 lg:grid-cols-[1fr_1.05fr] lg:py-24">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white/80 px-3.5 py-1.5 text-xs font-semibold text-brand-700 shadow-sm">
                <Sparkles className="h-3.5 w-3.5" />
                Fees, payments, reminders and AI in one workspace
              </div>

              <h1 className="mt-6 text-4xl font-bold leading-[1.1] tracking-tight text-slate-900 sm:text-5xl xl:text-[3.5rem]">
                Run your school&apos;s finances with{" "}
                <span className="text-brand-600">quiet confidence.</span>
              </h1>

              <p className="mt-6 max-w-xl text-base leading-relaxed text-slate-600 sm:text-lg">
                School360 AI brings students, fee structures, collections, accounting,
                WhatsApp reminders and grounded AI insights into a single multi-tenant
                platform built for how schools actually work.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link href="/register">
                  <Button size="lg">
                    Start your workspace <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <Link href="/login">
                  <Button size="lg" variant="secondary">
                    Sign in to dashboard
                  </Button>
                </Link>
              </div>

              <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs font-medium text-slate-600">
                {[
                  "Multi-tenant by design",
                  "No third-party keys to start",
                  "Grounded, auditable AI",
                ].map((item) => (
                  <span key={item} className="inline-flex items-center gap-1.5">
                    <Check className="h-3.5 w-3.5 text-emerald-600" />
                    {item}
                  </span>
                ))}
              </div>
            </div>

            <div className="relative">
              <div className="absolute -inset-4 rounded-[32px] bg-gradient-to-tr from-brand-500/15 via-sky-400/10 to-emerald-400/15 blur-2xl" />
              <div className="card-surface relative overflow-hidden bg-white/95 backdrop-blur">
                <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
                  <div className="flex items-center gap-2">
                    <span className="h-2.5 w-2.5 rounded-full bg-rose-300" />
                    <span className="h-2.5 w-2.5 rounded-full bg-amber-300" />
                    <span className="h-2.5 w-2.5 rounded-full bg-emerald-300" />
                  </div>
                  <span className="text-[11px] font-semibold text-slate-400">
                    School360 AI · Financial overview
                  </span>
                  <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[10px] font-semibold text-brand-700">
                    Preview
                  </span>
                </div>

                <div className="grid gap-4 p-5 sm:p-6">
                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-3.5">
                      <div className="flex items-center justify-between text-slate-400">
                        <span className="text-[11px] font-medium">Fees collected</span>
                        <CircleDollarSign className="h-4 w-4" />
                      </div>
                      <p className="mt-2 text-lg font-bold tracking-tight text-slate-900">₹18,42,500</p>
                      <p className="mt-0.5 text-[10px] font-semibold text-emerald-600">
                        84% of expected fees
                      </p>
                    </div>
                    <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-3.5">
                      <div className="flex items-center justify-between text-slate-400">
                        <span className="text-[11px] font-medium">Outstanding</span>
                        <ReceiptText className="h-4 w-4" />
                      </div>
                      <p className="mt-2 text-lg font-bold tracking-tight text-slate-900">₹3,51,000</p>
                      <p className="mt-0.5 text-[10px] font-semibold text-rose-600">
                        ₹78,000 overdue
                      </p>
                    </div>
                  </div>

                  <div className="rounded-2xl border border-slate-100 p-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-xs font-semibold text-slate-800">Fee collection trend</p>
                        <p className="text-[10px] text-slate-400">Collected against installment due months</p>
                      </div>
                      <span className="rounded-lg bg-brand-50 px-2 py-1 text-[10px] font-semibold text-brand-700">
                        12 months
                      </span>
                    </div>
                    <div className="mt-5 flex h-28 items-end gap-1.5 sm:gap-2">
                      {chartBars.map((height, index) => (
                        <div
                          key={index}
                          className="flex-1 rounded-t-md bg-gradient-to-t from-brand-500 to-brand-300"
                          style={{ height: `${height}%` }}
                        />
                      ))}
                    </div>
                  </div>

                  <div className="rounded-2xl border border-brand-100 bg-gradient-to-r from-brand-600 to-indigo-500 p-4 text-white">
                    <div className="flex items-start gap-3">
                      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-white/15">
                        <Sparkles className="h-4 w-4" />
                      </span>
                      <div>
                        <p className="text-xs font-semibold">AI finance copilot</p>
                        <p className="mt-1 text-[11px] leading-relaxed text-indigo-100">
                          &ldquo;Which classes have the highest outstanding fees this term?&rdquo;
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="border-y border-slate-100 bg-slate-50/70 py-14">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <p className="text-center text-xs font-semibold uppercase tracking-[0.2em] text-brand-600">
              Built for every kind of school
            </p>
            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {audiences.map((item) => (
                <div
                  key={item.title}
                  className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"
                >
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                    <item.icon className="h-5 w-5" />
                  </span>
                  <h2 className="mt-4 text-sm font-semibold text-slate-900">{item.title}</h2>
                  <p className="mt-1 text-xs leading-relaxed text-slate-500">{item.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="features" className="scroll-mt-20 py-20 sm:py-24">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-600">
                Everything connected
              </p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
                One platform from admission to audit.
              </h2>
              <p className="mt-4 text-base leading-relaxed text-slate-600">
                Replace scattered spreadsheets, manual reminders and disconnected payment
                logs with a single source of truth for your school.
              </p>
            </div>

            <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {features.map((feature) => (
                <div
                  key={feature.title}
                  className="group rounded-2xl border border-slate-200 bg-white p-6 transition hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-lg hover:shadow-brand-600/5"
                >
                  <span
                    className={`flex h-11 w-11 items-center justify-center rounded-2xl ${feature.tone}`}
                  >
                    <feature.icon className="h-5 w-5" />
                  </span>
                  <h3 className="mt-5 text-base font-semibold text-slate-900">
                    {feature.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-500">
                    {feature.text}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="workflow" className="scroll-mt-20 border-y border-slate-100 bg-slate-50/70 py-20 sm:py-24">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-600">
                How it works
              </p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
                From setup to insight in three steps.
              </h2>
            </div>

            <div className="mt-12 grid gap-6 lg:grid-cols-3">
              {steps.map((step) => (
                <div key={step.number} className="card-surface relative p-7">
                  <div className="flex items-center justify-between">
                    <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-600 text-white shadow-md shadow-brand-600/25">
                      <step.icon className="h-5 w-5" />
                    </span>
                    <span className="text-2xl font-bold tracking-tight text-slate-200">
                      {step.number}
                    </span>
                  </div>
                  <h3 className="mt-6 text-lg font-semibold text-slate-900">{step.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{step.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="security" className="scroll-mt-20 bg-slate-950 py-20 text-white sm:py-24">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="grid gap-12 lg:grid-cols-[0.9fr_1.1fr] lg:items-center">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-300">
                  Security & trust
                </p>
                <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">
                  Built with the discipline your books deserve.
                </h2>
                <p className="mt-4 text-base leading-relaxed text-slate-300">
                  Financial data is sensitive by default. School360 AI enforces tenant
                  boundaries, exact arithmetic and verified integrations at the platform
                  layer — not as an afterthought.
                </p>
                <Link href="/register" className="mt-8 inline-flex">
                  <Button className="bg-white text-slate-900 hover:bg-slate-100">
                    Create your workspace <ArrowUpRight className="h-4 w-4" />
                  </Button>
                </Link>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                {safeguards.map((item) => (
                  <div
                    key={item.title}
                    className="rounded-2xl border border-white/10 bg-white/5 p-5 backdrop-blur"
                  >
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/10 text-brand-200">
                      <item.icon className="h-5 w-5" />
                    </span>
                    <h3 className="mt-4 text-sm font-semibold">{item.title}</h3>
                    <p className="mt-2 text-xs leading-relaxed text-slate-300">
                      {item.text}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="integrations" className="scroll-mt-20 py-16 sm:py-20">
          <div className="mx-auto max-w-7xl px-5 sm:px-8">
            <div className="text-center">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-600">
                Pluggable by design
              </p>
              <h2 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
                Works with the tools you already rely on.
              </h2>
              <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-slate-600">
                Start with mock providers and swap in live credentials whenever you are
                ready — no code changes required.
              </p>
            </div>
            <div className="mt-9 flex flex-wrap justify-center gap-2.5">
              {integrations.map((name) => (
                <span
                  key={name}
                  className="rounded-full border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-700"
                >
                  {name}
                </span>
              ))}
            </div>
          </div>
        </section>

        <section className="px-5 pb-20 sm:px-8 sm:pb-24">
          <div className="relative mx-auto max-w-7xl overflow-hidden rounded-3xl bg-gradient-to-r from-brand-600 via-indigo-600 to-brand-700 px-6 py-14 text-center text-white sm:px-12 sm:py-16">
            <div className="grid-noise absolute inset-0 opacity-30" />
            <div className="relative mx-auto max-w-2xl">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3.5 py-1.5 text-xs font-semibold">
                <CalendarCheck2 className="h-3.5 w-3.5" /> Ready when you are
              </span>
              <h2 className="mt-5 text-3xl font-bold tracking-tight sm:text-4xl">
                Bring clarity to every fee, payment and term.
              </h2>
              <p className="mt-4 text-base leading-relaxed text-indigo-100">
                Set up your school workspace and see collections, dues and parent
                communication come together in one place.
              </p>
              <div className="mt-8 flex flex-wrap justify-center gap-3">
                <Link href="/register">
                  <Button size="lg" className="bg-white text-brand-700 hover:bg-indigo-50">
                    Create your school <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <Link href="/login">
                  <Button
                    size="lg"
                    variant="outline"
                    className="border-white/30 bg-white/10 text-white hover:bg-white/20"
                  >
                    Sign in
                  </Button>
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto grid max-w-7xl gap-10 px-5 py-12 sm:px-8 md:grid-cols-[1.4fr_1fr_1fr]">
          <div>
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white">
                <GraduationCap className="h-5 w-5" />
              </span>
              <span className="text-sm font-bold tracking-tight text-slate-900">
                School360 AI
              </span>
            </div>
            <p className="mt-4 max-w-sm text-sm leading-relaxed text-slate-500">
              Multi-tenant school management, finance, fee collection, WhatsApp reminders
              and AI marketing platform.
            </p>
            <p className="mt-4 inline-flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <Wallet className="h-3.5 w-3.5 text-brand-600" />
              FastAPI · Next.js · PostgreSQL · Celery
            </p>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-900">
              Explore
            </h3>
            <ul className="mt-4 space-y-2.5 text-sm text-slate-500">
              {navigation.map((item) => (
                <li key={item.href}>
                  <a href={item.href} className="transition hover:text-brand-600">
                    {item.label}
                  </a>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-900">
              Get started
            </h3>
            <ul className="mt-4 space-y-2.5 text-sm text-slate-500">
              <li>
                <Link href="/register" className="transition hover:text-brand-600">
                  Create a school
                </Link>
              </li>
              <li>
                <Link href="/login" className="transition hover:text-brand-600">
                  Sign in
                </Link>
              </li>
              <li>
                <Link href="/dashboard" className="transition hover:text-brand-600">
                  Dashboard
                </Link>
              </li>
            </ul>
          </div>
        </div>
        <div className="border-t border-slate-100 px-5 py-5 text-center text-xs text-slate-400 sm:px-8">
          © {new Date().getFullYear()} School360 AI. Built for schools, finance teams and
          families.
        </div>
      </footer>
    </div>
  );
}
