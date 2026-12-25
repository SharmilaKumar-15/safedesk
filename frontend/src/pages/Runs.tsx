import { useNavigate, Link } from "react-router-dom";
import { api } from "../api";
import { ErrorText, PageHead, StatusTag } from "../components/Ui";
import { money, time } from "../format";
import { useLoad } from "../hooks";

export function Runs() {
  const runs = useLoad(() => api.runs(), "runs", 4000);
  const navigate = useNavigate();

  return (
    <>
      <PageHead title="Runs">One run is the agent's full work on one customer message. Open a run to see every step.</PageHead>
      <ErrorText>{runs.error}</ErrorText>
      {runs.data?.length === 0 && (
        <div className="card empty">
          <p>No runs yet.</p>
          <Link to="/try">Send a first message</Link>
        </div>
      )}
      {!!runs.data?.length && (
        <div className="card table-wrap">
          <table className="clickable">
            <thead>
              <tr>
                <th>Customer message</th>
                <th>Status</th>
                <th>Started</th>
                <th className="number">Model calls</th>
                <th className="number">Cost</th>
              </tr>
            </thead>
            <tbody>
              {runs.data.map((run) => (
                <tr key={run.id} onClick={() => navigate(`/runs/${run.id}`)}>
                  <td>
                    <Link to={`/runs/${run.id}`}>{run.message}</Link>
                    <small>{run.customer}</small>
                  </td>
                  <td>
                    <StatusTag status={run.status} />
                  </td>
                  <td className="nowrap">{time(run.created_at)}</td>
                  <td className="number">{run.llm_calls}</td>
                  <td className="number">{money(run.cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
