import { useState } from "react";
import type { Overview } from "../api";
import { money } from "../format";

const label = (date: string) =>
  new Date(`${date}T00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });

/** One bar per day. Hover or focus a bar to read it. The same numbers are in the table below. */
export function DailyRuns({ days }: { days: Overview["days"] }) {
  const [active, setActive] = useState<number>();
  const top = Math.max(4, ...days.map((day) => day.runs));
  const shown = active === undefined ? undefined : days[active];

  return (
    <figure className="card chart">
      <figcaption>
        <h2>Requests per day</h2>
        <span>
          {shown ? `${label(shown.date)}: ${shown.runs} requests, ${money(shown.cost_usd)}` : "Last 14 days"}
        </span>
      </figcaption>
      <div className="bars" onMouseLeave={() => setActive(undefined)}>
        <span className="scale">{top}</span>
        {days.map((day, index) => (
          <button
            key={day.date}
            aria-label={`${label(day.date)}: ${day.runs} requests`}
            className={index === active ? "active" : ""}
            onMouseEnter={() => setActive(index)}
            onFocus={() => setActive(index)}
            onBlur={() => setActive(undefined)}
          >
            <i style={{ height: `${(100 * day.runs) / top}%` }} />
          </button>
        ))}
      </div>
      <div className="axis">
        <span>{label(days[0].date)}</span>
        <span>{label(days[days.length - 1].date)}</span>
      </div>
      <details>
        <summary>Show as a table</summary>
        <table>
          <thead>
            <tr>
              <th>Day</th>
              <th className="number">Requests</th>
              <th className="number">Cost</th>
            </tr>
          </thead>
          <tbody>
            {days.map((day) => (
              <tr key={day.date}>
                <td>{label(day.date)}</td>
                <td className="number">{day.runs}</td>
                <td className="number">{money(day.cost_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

const OUTCOMES: Record<string, string> = {
  automatic: "Ran automatically",
  approved: "Approved by a person",
  waiting: "Waiting for a person",
  rejected: "Rejected by a person",
  blocked: "Blocked by a rule",
  failed: "Failed",
};

/** What happened to every action the agent asked for. */
export function ActionOutcomes({ outcomes }: { outcomes: Overview["outcomes"] }) {
  const top = Math.max(1, ...Object.values(outcomes));
  return (
    <figure className="card chart">
      <figcaption>
        <h2>What happened to actions</h2>
        <span>Last 14 days</span>
      </figcaption>
      <dl className="outcomes">
        {Object.entries(outcomes).map(([name, count]) => (
          <div key={name}>
            <dt>{OUTCOMES[name] ?? name}</dt>
            <dd>
              <i style={{ width: `${(100 * count) / top}%` }} />
              <b>{count}</b>
            </dd>
          </div>
        ))}
      </dl>
    </figure>
  );
}
