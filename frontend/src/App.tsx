import { useEffect, useState } from "react";

import { EvaluationPage } from "./pages/EvaluationPage";
import { IngestionPage } from "./pages/IngestionPage";
import { QueryPage } from "./pages/QueryPage";
import { dataOSClient } from "./services/api";

type Page = "query" | "ingestion" | "evaluation";

const nav: Array<{ id: Page; label: string; eyebrow: string }> = [
  { id: "query", label: "智能问数", eyebrow: "ASK" },
  { id: "ingestion", label: "数据接入", eyebrow: "INGEST" },
  { id: "evaluation", label: "评估实验", eyebrow: "EVAL" },
];

function pageFromHash(): Page {
  const value = window.location.hash.replace("#", "");
  return nav.some((item) => item.id === value) ? value as Page : "query";
}

export function App() {
  const [page, setPage] = useState<Page>(pageFromHash);
  const [health, setHealth] = useState<{ status: string; mode: string }>({ status: "checking", mode: "LOCAL" });

  useEffect(() => {
    const onHash = () => setPage(pageFromHash());
    window.addEventListener("hashchange", onHash);
    void dataOSClient.health().then(setHealth).catch(() => setHealth({ status: "offline", mode: "LOCAL" }));
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#query" aria-label="DataOS 首页">
          <span className="brand-mark">D</span>
          <span><strong>DataOS</strong><small>Semantic Governance</small></span>
        </a>
        <nav aria-label="主导航">
          {nav.map((item) => (
            <a
              href={`#${item.id}`}
              key={item.id}
              className={page === item.id ? "nav-active" : ""}
              onClick={() => setPage(item.id)}
            >
              <small>{item.eyebrow}</small>{item.label}
            </a>
          ))}
        </nav>
        <div className="system-state">
          <span className={`system-light system-${health.status}`} />
          <div><strong>{health.mode}</strong><small>{health.status === "ok" ? "服务正常" : health.status === "checking" ? "连接中" : "等待后端"}</small></div>
        </div>
      </header>
      <main>
        {page === "query" && <QueryPage />}
        {page === "ingestion" && <IngestionPage />}
        {page === "evaluation" && <EvaluationPage />}
      </main>
      <footer className="app-footer">
        <span>DataOS · 合成数据驱动的个人作品</span>
        <span>完全离线核心链路 · 不代表任何真实机构</span>
      </footer>
    </div>
  );
}
