import { useState } from "react";
import { PackagePage } from "./features/package";
import { SearchPage } from "./features/search";

type Tab = "search" | "package";

export function App() {
  const [tab, setTab] = useState<Tab>("search");

  return (
    <main className="app">
      <header>
        <h1>AI Matching Prototype</h1>
        <p className="hint">Demo data only — not affiliated with any real booking platform.</p>
        <nav className="tabs">
          <button
            className={tab === "search" ? "tab tab-active" : "tab"}
            onClick={() => setTab("search")}
          >
            Search
          </button>
          <button
            className={tab === "package" ? "tab tab-active" : "tab"}
            onClick={() => setTab("package")}
          >
            Package page
          </button>
        </nav>
      </header>
      {tab === "search" ? <SearchPage /> : <PackagePage />}
    </main>
  );
}
