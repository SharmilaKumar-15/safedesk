import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type Approval } from "../api";
import { Decision } from "../components/Decision";
import { ErrorText, PageHead, StatusTag, ValueList } from "../components/Ui";
import { actionLabel, ago } from "../format";
import { useLoad } from "../hooks";

export function Approvals() {
  const [show, setShow] = useState<"waiting" | "decided">("waiting");
  const list = useLoad(() => api.approvals(show), show, 3000);

  return (
    <>
      <PageHead title="Approvals">The agent stopped here because a safety rule needs a person to decide.</PageHead>
      <div className="tabs" role="group" aria-label="Filter">
        <button aria-pressed={show === "waiting"} onClick={() => setShow("waiting")}>
          Waiting
        </button>
        <button aria-pressed={show === "decided"} onClick={() => setShow("decided")}>
          Decided
        </button>
      </div>
      <ErrorText>{list.error}</ErrorText>
      {list.data?.length === 0 && (
        <div className="card empty">
          <p>{show === "waiting" ? "Nothing needs your approval right now." : "No decisions yet."}</p>
          {show === "waiting" && <Link to="/try">Try a large refund or a cancellation to see one</Link>}
        </div>
      )}
      <div className="approvals">
        {list.data?.map((approval) => (
          <ApprovalCard key={approval.id} approval={approval} onDone={list.reload} />
        ))}
      </div>
    </>
  );
}

function ApprovalCard({ approval, onDone }: { approval: Approval; onDone: () => void }) {
  const waiting = approval.status === "pending";
  return (
    <article className={`card approval ${waiting ? "waiting" : ""}`}>
      <header>
        <h2>{actionLabel(approval.action)}</h2>
        <StatusTag status={approval.status} />
      </header>
      <blockquote>
        {approval.message}
        <footer>
          {approval.customer.name}, {ago(approval.created_at)}
        </footer>
      </blockquote>
      <ValueList values={approval.arguments} />
      <p className="hint">Why it needs you: {approval.reason}.</p>
      {waiting ? (
        <Decision callId={approval.id} onDone={onDone} />
      ) : (
        <p className="hint">
          Decided by {approval.decided_by}
          {approval.decided_at && `, ${ago(approval.decided_at)}`}
          {approval.note && `. Note: ${approval.note}`}
        </p>
      )}
      <Link className="more" to={`/runs/${approval.run_id}`}>
        See every step
      </Link>
    </article>
  );
}
