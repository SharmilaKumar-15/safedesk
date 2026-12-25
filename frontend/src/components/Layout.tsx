import { useEffect } from "react";
import { NavLink, Outlet, useOutletContext } from "react-router-dom";
import { api, type Me } from "../api";
import { useLoad } from "../hooks";

const PAGES = [
  ["/try", "Try it"],
  ["/approvals", "Approvals"],
  ["/runs", "Runs"],
  ["/knowledge", "Knowledge"],
  ["/actions", "Actions"],
  ["/overview", "Overview"],
];

/** Pages use this to know which business is signed in. */
export const useMe = () => useOutletContext<Me>();

export function Layout({ onSignOut }: { onSignOut: () => void }) {
  const me = useLoad(api.me, "me");
  const waiting = useLoad(() => api.approvals("waiting"), "waiting", 4000);
  const count = waiting.data?.length ?? 0;

  useEffect(() => {
    document.title = count ? `(${count}) SafeDesk` : "SafeDesk";
  }, [count]);

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <img src="/logo.svg" alt="" width="28" height="28" />
          SafeDesk
        </div>
        <nav aria-label="Main">
          {PAGES.map(([path, label]) => (
            <NavLink key={path} to={path}>
              {label}
              {path === "/approvals" && count > 0 && (
                <span className="badge" aria-label={`${count} waiting`}>
                  {count}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
        {me.data && (
          <div className="account">
            <strong>{me.data.business.name}</strong>
            <span>Signed in as {me.data.name}</span>
            <button className="link" onClick={onSignOut}>
              Switch business
            </button>
          </div>
        )}
      </aside>
      <main>
        {me.error && (
          <p className="error" role="alert">
            {me.error}{" "}
            <button className="link" onClick={onSignOut}>
              Sign in again
            </button>
          </p>
        )}
        {me.data && <Outlet context={me.data} />}
      </main>
    </div>
  );
}
