import type { RunDetail, Step } from "../api";
import { actionLabel, duration, money } from "../format";
import { Decision } from "./Decision";
import { ValueList } from "./Ui";

const KIND: Record<Step["kind"], string> = {
  search: "Search",
  model: "Think",
  rule: "Check rule",
  approval: "Person",
  action: "Act",
  reply: "Reply",
  error: "Problem",
};

/** Every step of a run, and the decision box while it waits for a person. */
export function Timeline({ run, onChange }: { run: RunDetail; onChange: () => void }) {
  return (
    <ol className="timeline">
      {run.steps.map((step) => (
        <li key={step.id} className={toneOf(step)}>
          <span className="kind">{KIND[step.kind]}</span>
          <div className="step">
            <strong>{withLabels(step.title)}</strong>
            <StepDetail step={step} />
          </div>
          {step.duration_ms !== null && <span className="took">{duration(step.duration_ms)}</span>}
        </li>
      ))}
      {run.waiting.map((call) => (
        <li key={call.id} className="wait gate">
          <span className="kind">Your turn</span>
          <div className="step">
            <strong>{actionLabel(call.action)}?</strong>
            <ValueList values={call.arguments} />
            <Decision callId={call.id} onDone={onChange} />
          </div>
        </li>
      ))}
      {(run.status === "queued" || run.status === "running") && (
        <li className="working">
          <span className="kind">Working</span>
          <div className="step">The agent is on the next step.</div>
        </li>
      )}
    </ol>
  );
}

function StepDetail({ step }: { step: Step }) {
  const { detail } = step;
  switch (step.kind) {
    case "search":
      return detail.results?.length ? <p>{detail.results.map((r: { title: string }) => r.title).join(", ")}</p> : null;
    case "model":
      return (
        <p>
          {detail.input_tokens + detail.output_tokens} tokens, {money(detail.cost_usd)}
        </p>
      );
    case "rule":
      return <p>{detail.reason}</p>;
    case "action":
      return (
        <p>
          {detail.result?.message}
          {detail.attempts > 1 && ` (tried ${detail.attempts} times)`}
        </p>
      );
    case "approval":
      return detail.note ? <p>Note: {detail.note}</p> : null;
    case "error":
      return <p>{detail.reason}</p>;
    default:
      return null;
  }
}

function toneOf(step: Step): string {
  if (step.kind === "error" || / (failed|blocked|not valid|is blocked)/.test(step.title)) return "bad";
  if (step.title.includes("needs approval")) return "wait";
  if (step.title.includes("rejected")) return "bad";
  if (step.kind === "rule" || step.kind === "approval") return "good";
  return "";
}

/** Show refund_order as "refund order" inside a sentence. */
const withLabels = (title: string) => title.replace(/\b[a-z]+(_[a-z]+)+\b/g, (name) => name.replaceAll("_", " "));
