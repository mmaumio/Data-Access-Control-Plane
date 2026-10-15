import { useEffect, useState } from "react";

import { api, getToken, setUnauthorizedHandler } from "./api";
import { AuditLog } from "./pages/AuditLog";
import { Catalogue } from "./pages/Catalogue";
import { Login } from "./pages/Login";
import { MyRequests } from "./pages/MyRequests";
import { ReviewQueue } from "./pages/ReviewQueue";
import type { Role, User } from "./types";

type View = "catalogue" | "mine" | "review" | "audit";

const NAV: { view: View; label: string; roles: Role[] }[] = [
  { view: "catalogue", label: "Catalogue", roles: ["analyst", "data_owner", "admin"] },
  { view: "mine", label: "My requests", roles: ["analyst", "data_owner", "admin"] },
  { view: "review", label: "Review queue", roles: ["data_owner", "admin"] },
  { view: "audit", label: "Audit log", roles: ["admin"] },
];

const ROLE_LABEL: Record<Role, string> = {
  analyst: "Analyst",
  data_owner: "Data owner",
  admin: "Admin",
};

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(() => getToken() !== null);
  const [view, setView] = useState<View>("catalogue");

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null));
    if (!getToken()) return;
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setChecking(false));
  }, []);

  if (checking) return null;
  if (!user) {
    return (
      <Login
        onLogin={(u) => {
          setUser(u);
          setView("catalogue");
        }}
      />
    );
  }

  const items = NAV.filter((n) => n.roles.includes(user.role));

  return (
    <div className="shell">
      <header className="topbar">
        <span className="brand">Data Access Control Plane</span>
        <nav aria-label="Main">
          {items.map((n) => (
            <button
              key={n.view}
              className={view === n.view ? "nav-item is-active" : "nav-item"}
              aria-current={view === n.view ? "page" : undefined}
              onClick={() => setView(n.view)}
            >
              {n.label}
            </button>
          ))}
        </nav>
        <div className="whoami">
          <span>
            {user.name}
            <span className="muted"> {ROLE_LABEL[user.role]}</span>
          </span>
          <button
            className="btn btn-quiet"
            onClick={() => {
              api.logout();
              setUser(null);
            }}
          >
            Sign out
          </button>
        </div>
      </header>
      <main className="content">
        {view === "catalogue" && <Catalogue user={user} />}
        {view === "mine" && <MyRequests />}
        {view === "review" && <ReviewQueue />}
        {view === "audit" && <AuditLog />}
      </main>
    </div>
  );
}
