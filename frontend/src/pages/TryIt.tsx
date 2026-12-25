import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Chat } from "../components/Chat";
import { useMe } from "../components/Layout";
import { Timeline } from "../components/Timeline";
import { ErrorText, PageHead, StatusTag } from "../components/Ui";
import { useLoad, useTask } from "../hooks";

/** The customer's side and the business's side, next to each other. */
export function TryIt() {
  const { slug } = useMe().business;
  const saved = `safedesk-try-${slug}`;
  const [chatId, setChatId] = useState(sessionStorage.getItem(saved));
  const business = useLoad(() => api.business(slug), slug);
  const task = useTask();

  function start() {
    return task.run(async () => {
      const { id } = await api.startChat(slug, "Arjun Mehta", "arjun@example.com");
      sessionStorage.setItem(saved, id);
      setChatId(id);
    });
  }

  return (
    <>
      <PageHead title="Try it">
        Write as the customer on the left. Watch each step on the right, and decide when the agent asks you.
      </PageHead>
      <ErrorText>{business.error ?? task.error}</ErrorText>
      <div className="try">
        {business.data && chatId ? (
          <Chat key={chatId} business={business.data} conversationId={chatId} />
        ) : (
          <div className="card empty">
            <p>You will chat as Arjun, a customer with real orders or bookings in the demo.</p>
            <button className="primary" disabled={task.busy || !business.data} onClick={start}>
              Start a chat
            </button>
          </div>
        )}
        <Behind chatId={chatId} onRestart={start} />
      </div>
    </>
  );
}

function Behind({ chatId, onRestart }: { chatId: string | null; onRestart: () => void }) {
  const runs = useLoad(() => (chatId ? api.runs(chatId) : Promise.resolve([])), chatId ?? "", 1200);
  const [picked, setPicked] = useState<string>();
  // Show the newest request, unless the user picked another one.
  const list = runs.data ?? [];
  const current = list.find((run) => run.id === picked) ?? list[0];

  return (
    <section className="card behind" aria-label="What the agent is doing">
      <header>
        <h2>What the agent is doing</h2>
        {chatId && (
          <button className="link" onClick={onRestart}>
            New chat
          </button>
        )}
      </header>
      {list.length > 1 && (
        <div className="tabs" role="group" aria-label="Requests in this chat">
          {[...list].reverse().map((run, index) => (
            <button key={run.id} aria-pressed={run.id === current?.id} title={run.message} onClick={() => setPicked(run.id === list[0].id ? undefined : run.id)}>
              {index + 1}
              {run.status === "waiting_approval" && <span className="dot" aria-label="needs approval" />}
            </button>
          ))}
        </div>
      )}
      {current ? <Steps key={current.id} runId={current.id} /> : <p className="hint">Send a message to see the steps here.</p>}
      <ErrorText>{runs.error}</ErrorText>
    </section>
  );
}

function Steps({ runId }: { runId: string }) {
  const run = useLoad(() => api.run(runId), runId, 1200);
  if (!run.data) return <ErrorText>{run.error}</ErrorText>;
  return (
    <>
      <div className="run-line">
        <StatusTag status={run.data.status} />
        <q>{run.data.message}</q>
      </div>
      <Timeline run={run.data} onChange={run.reload} />
      <Link className="more" to={`/runs/${runId}`}>
        Open the full run
      </Link>
    </>
  );
}
