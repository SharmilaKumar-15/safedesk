// Small pieces that many pages use.

import type { ReactNode } from "react";
import type { Values } from "../api";

export function PageHead({ title, children }: { title: string; children: ReactNode }) {
  return (
    <header className="page-head">
      <h1>{title}</h1>
      <p>{children}</p>
    </header>
  );
}

const STATUS: Record<string, [label: string, tone: string]> = {
  queued: ["In queue", "quiet"],
  running: ["Working", "quiet"],
  waiting_approval: ["Needs approval", "wait"],
  pending: ["Needs approval", "wait"],
  completed: ["Done", "good"],
  succeeded: ["Approved, done", "good"],
  approved: ["Approved", "good"],
  failed: ["Failed", "bad"],
  rejected: ["Rejected", "bad"],
  blocked: ["Blocked", "bad"],
};

export function StatusTag({ status }: { status: string }) {
  const [label, tone] = STATUS[status] ?? [status, "quiet"];
  return <span className={`tag ${tone}`}>{label}</span>;
}

export function ValueList({ values }: { values: Values }) {
  const entries = Object.entries(values);
  if (!entries.length) return null;
  return (
    <dl className="values">
      {entries.map(([name, value]) => (
        <div key={name}>
          <dt>{name.replaceAll("_", " ")}</dt>
          <dd>{typeof value === "number" ? value.toLocaleString("en-IN") : String(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

export function ErrorText({ children }: { children?: string }) {
  return children ? (
    <p className="error" role="alert">
      {children}
    </p>
  ) : null;
}
