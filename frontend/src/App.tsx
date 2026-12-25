import { useState } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { session } from "./api";
import { Layout } from "./components/Layout";
import { Actions } from "./pages/Actions";
import { Approvals } from "./pages/Approvals";
import { CustomerChat } from "./pages/CustomerChat";
import { Knowledge } from "./pages/Knowledge";
import { Overview } from "./pages/Overview";
import { RunPage } from "./pages/RunPage";
import { Runs } from "./pages/Runs";
import { SignIn } from "./pages/SignIn";
import { TryIt } from "./pages/TryIt";

export function App() {
  const [staffKey, setStaffKey] = useState(session.get());
  const navigate = useNavigate();

  function signIn(key: string) {
    session.set(key);
    setStaffKey(key);
    navigate("/try");
  }
  function signOut() {
    session.clear();
    setStaffKey(null);
    navigate("/");
  }

  return (
    <Routes>
      <Route path="/chat/:slug" element={<CustomerChat />} />
      {staffKey ? (
        // The key makes React start fresh when the business changes.
        <Route key={staffKey} element={<Layout key={staffKey} onSignOut={signOut} />}>
          <Route path="/try" element={<TryIt />} />
          <Route path="/approvals" element={<Approvals />} />
          <Route path="/runs" element={<Runs />} />
          <Route path="/runs/:id" element={<RunPage />} />
          <Route path="/knowledge" element={<Knowledge />} />
          <Route path="/actions" element={<Actions />} />
          <Route path="/overview" element={<Overview />} />
          <Route path="*" element={<Navigate to="/try" replace />} />
        </Route>
      ) : (
        <Route path="*" element={<SignIn onSignIn={signIn} />} />
      )}
    </Routes>
  );
}
