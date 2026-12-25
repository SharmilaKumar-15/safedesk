import { useState } from "react";
import { api } from "../api";
import { useTask } from "../hooks";
import { ErrorText } from "./Ui";

/** The approve and reject buttons, with an optional note for the customer. */
export function Decision({ callId, onDone }: { callId: string; onDone: () => void }) {
  const [note, setNote] = useState("");
  const task = useTask();

  async function decide(approve: boolean) {
    await task.run(() => api.decide(callId, approve, note));
    onDone(); // also after an error: someone else may have decided first
  }

  return (
    <div className="decision">
      <input
        aria-label="Note for the customer"
        placeholder="Note the customer will see"
        maxLength={300}
        value={note}
        onChange={(event) => setNote(event.target.value)}
      />
      <div className="buttons">
        <button className="approve" disabled={task.busy} onClick={() => decide(true)}>
          Approve
        </button>
        <button className="reject" disabled={task.busy} onClick={() => decide(false)}>
          Reject
        </button>
      </div>
      <ErrorText>{task.error}</ErrorText>
    </div>
  );
}
