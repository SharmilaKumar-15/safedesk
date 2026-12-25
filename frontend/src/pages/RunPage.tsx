import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { Timeline } from "../components/Timeline";
import { ErrorText, StatusTag } from "../components/Ui";
import { money, time } from "../format";
import { useLoad, useTask } from "../hooks";

export function RunPage() {
  const { id = "" } = useParams();
  const { data: run, error, reload } = useLoad(() => api.run(id), id, 2000);
  const retry = useTask();

  return (
    <div className="narrow">
      <Link className="more" to="/runs">
        All runs
      </Link>
      <ErrorText>{error}</ErrorText>
      {run && (
        <>
          <header className="page-head">
            <h1>{run.message}</h1>
            <p>
              {run.customer}, {time(run.created_at)}
            </p>
          </header>
          <dl className="facts">
            <div>
              <dt>Status</dt>
              <dd>
                <StatusTag status={run.status} />
              </dd>
            </div>
            <div>
              <dt>Model calls</dt>
              <dd>{run.llm_calls}</dd>
            </div>
            <div>
              <dt>Tokens</dt>
              <dd>{run.tokens.toLocaleString()}</dd>
            </div>
            <div>
              <dt>Cost</dt>
              <dd>{money(run.cost_usd)}</dd>
            </div>
          </dl>
          {run.status === "failed" && (
            <div className="notice">
              <p>{run.error}</p>
              <button disabled={retry.busy} onClick={() => retry.run(() => api.retryRun(run.id)).then(reload)}>
                Try again from the last step
              </button>
              <ErrorText>{retry.error}</ErrorText>
            </div>
          )}
          <section className="card">
            <Timeline run={run} onChange={reload} />
          </section>
        </>
      )}
    </div>
  );
}
