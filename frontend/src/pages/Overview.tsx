import { Link } from "react-router-dom";
import { api } from "../api";
import { ActionOutcomes, DailyRuns } from "../components/Charts";
import { ErrorText, PageHead } from "../components/Ui";
import { money } from "../format";
import { useLoad } from "../hooks";

export function Overview() {
  const { data, error } = useLoad(api.overview, "overview", 5000);
  return (
    <>
      <PageHead title="Overview">How much the agent handles alone, what it asks you about, and what it costs.</PageHead>
      <ErrorText>{error}</ErrorText>
      {data && (
        <>
          <dl className="stats">
            <div>
              <dt>Solved without a person</dt>
              <dd>{data.without_person_percent === null ? "No data" : `${data.without_person_percent}%`}</dd>
              <span>of finished requests, 14 days</span>
            </div>
            <div>
              <dt>Requests</dt>
              <dd>{data.total_runs}</dd>
              <span>{data.failed} failed, 14 days</span>
            </div>
            <div>
              <dt>Waiting for you</dt>
              <dd>{data.waiting}</dd>
              <span>{data.waiting ? <Link to="/approvals">Open approvals</Link> : "Nothing to decide"}</span>
            </div>
            <div>
              <dt>AI cost today</dt>
              <dd>{money(data.cost_today_usd)}</dd>
              <span>of {money(data.daily_budget_usd)} daily budget</span>
            </div>
          </dl>
          <div className="charts">
            <DailyRuns days={data.days} />
            <ActionOutcomes outcomes={data.outcomes} />
          </div>
        </>
      )}
    </>
  );
}
