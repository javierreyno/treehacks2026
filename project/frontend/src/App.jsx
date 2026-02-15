import { useState, useEffect, useRef } from "react";

const API_URL = import.meta.env.VITE_API_URL || "";

const BRAND = "#278a47";
const BRAND_LIGHT = "#4db86a";

// Strip excessive markdown formatting from agent responses
function cleanResponse(text) {
  return text
    .replace(/#{1,4}\s*/g, "")           // remove markdown headers
    .replace(/\*\*\*(.+?)\*\*\*/g, "$1") // bold+italic
    .replace(/\*\*(.+?)\*\*/g, "$1")     // bold
    .replace(/\*(.+?)\*/g, "$1")         // italic
    .replace(/^[-]{3,}$/gm, "")          // horizontal rules
    .replace(/\n{3,}/g, "\n\n")          // collapse excessive newlines
    .trim();
}

export default function App() {
  const [view, setView] = useState("chat"); // "chat" | "dashboard" | "upload"
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [dashboardData, setDashboardData] = useState(null);
  const [correlations, setCorrelations] = useState(null);
  const [weeklySuggestions, setWeeklySuggestions] = useState(null);
  const messagesEndRef = useRef(null);
  const lastUploadTimestamp = useRef(null);

  // Auto-scroll chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Poll for new RPi uploads and show them in chat
  useEffect(() => {
    const poll = setInterval(async () => {
      try {
        const url = lastUploadTimestamp.current
          ? `${API_URL}/api/plates/recent?since=${encodeURIComponent(lastUploadTimestamp.current)}`
          : `${API_URL}/api/plates/recent`;
        const res = await fetch(url);
        const data = await res.json();
        const uploads = data.uploads || [];
        if (uploads.length > 0) {
          // On first poll, show only the most recent upload as a catch-up;
          // on subsequent polls, show all new uploads
          const isFirstPoll = !lastUploadTimestamp.current;
          const newUploads = isFirstPoll ? uploads.slice(-1) : uploads;
          lastUploadTimestamp.current = uploads[uploads.length - 1].timestamp;
          for (const upload of newUploads) {
            if (upload.items && upload.items.length > 0) {
              const summary = upload.items
                .map((i) => {
                  const item = i.item.replace(/_/g, " ");
                  const pct = i.pct_remaining || 0;
                  const weight = i.est_weight_g || 0;
                  return `${item}: ${pct}% food remaining on plate (~${weight}g waste) [${i.risk_level} risk]`;
                })
                .join("\n");
              setMessages((prev) => [
                ...prev,
                { role: "assistant", content: `Plate scanned!\n\n${summary}\n\nTotal waste: ${upload.summary.estimated_waste_g}g` },
              ]);
              loadDashboardData();
            }
          }
        }
      } catch (e) {
        // Polling failure is non-critical
      }
    }, 5000);
    return () => clearInterval(poll);
  }, []);

  // Load dashboard data
  const loadDashboardData = () => {
    fetch(`${API_URL}/api/dashboard/summary`)
      .then((r) => r.json())
      .then(setDashboardData)
      .catch(console.error);
    fetch(`${API_URL}/api/dashboard/correlations`)
      .then((r) => r.json())
      .then(setCorrelations)
      .catch(console.error);
    fetch(`${API_URL}/api/dashboard/weekly-suggestions`)
      .then((r) => r.json())
      .then(setWeeklySuggestions)
      .catch(console.error);
  };

  useEffect(() => {
    if (view === "dashboard") {
      loadDashboardData();
    }
  }, [view]);

  // Send chat message
  const sendMessage = async () => {
    if (!input.trim() || loading) return;
    const userMsg = { role: "user", content: input };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await fetch(`${API_URL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: input,
          conversation_history: messages,
        }),
      });
      const data = await res.json();
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.response, tools: data.tools_used },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Sorry, I couldn't connect to the server." },
      ]);
    }
    setLoading(false);
  };

  // Upload plate photo
  const uploadPhoto = async (file) => {
    const formData = new FormData();
    formData.append("file", file);

    // Auto-detect meal period based on current time
    const hour = new Date().getHours();
    let meal_period;
    if (hour < 11) {
      meal_period = "breakfast";
    } else if (hour >= 11 && hour < 14) {
      meal_period = "lunch";
    } else if (hour >= 17) {
      meal_period = "dinner";
    } else {
      meal_period = "lunch"; // Default for afternoon (2-5pm)
    }
    formData.append("meal_period", meal_period);

    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/api/plates/upload`, {
        method: "POST",
        body: formData,
      });
      const data = await res.json();

      // Always reload dashboard data after upload (so it's ready when user switches to dashboard)
      loadDashboardData();

      // Add result as a chat message
      const summary = data.items
        .map((i) => {
          const item = i.item.replace(/_/g, " ");
          const pct = i.pct_remaining || 0;
          const weight = i.est_weight_g || 0;
          return `${item}: ${pct}% food remaining on plate (~${weight}g waste) [${i.risk_level} risk]`;
        })
        .join("\n");
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Plate analyzed!\n\n${summary}\n\nTotal waste: ${data.summary.estimated_waste_g}g\n\nDashboard updated.` },
      ]);
      setView("chat");
    } catch (err) {
      console.error(err);
    }
    setLoading(false);
  };

  // Clear all data
  const clearData = async () => {
    if (!confirm("Are you sure you want to reset to the minimal dataset? This will remove any uploaded data.")) return;

    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/api/data/clear`, { method: "POST" });
      const data = await res.json();

      // Reload dashboard data immediately
      loadDashboardData();

      alert("Data reset to minimal dataset.");
    } catch (err) {
      console.error(err);
      alert("Failed to reset data");
    }
    setLoading(false);
  };

  // Restore original data
  const restoreData = async () => {
    if (!confirm("Are you sure you want to restore the original data?")) return;

    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/api/data/restore`, { method: "POST" });
      const data = await res.json();

      // Reload dashboard data immediately
      loadDashboardData();

      alert("Data restored to original state.");
    } catch (err) {
      console.error(err);
      alert("Failed to restore data");
    }
    setLoading(false);
  };

  return (
    <div style={{ height: "100vh", display: "flex", flexDirection: "column", background: "#1e1e1e", color: "#e0e0e0", fontFamily: "system-ui, -apple-system, sans-serif" }}>
      {/* Header */}
      <header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "15px 25px", borderBottom: "1px solid #2d2d2d" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 40, height: 40, borderRadius: 8, border: `2px dashed ${BRAND}`, display: "flex", alignItems: "center", justifyContent: "center", overflow: "hidden", flexShrink: 0 }}>
            <img
              src="/logo.png"
              alt="Pare"
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
              onError={(e) => { e.target.style.display = "none"; e.target.nextSibling.style.display = "flex"; }}
            />
            <span style={{ color: "#555", fontSize: 11, display: "none", alignItems: "center", justifyContent: "center", width: "100%", height: "100%" }}>Logo</span>
          </div>
          <img
            src="/logo_text.png"
            alt="Pare"
            style={{ height: 28, objectFit: "contain" }}
            onError={(e) => { e.target.style.display = "none"; e.target.nextSibling.style.display = "inline"; }}
          />
          <span style={{ fontSize: 22, fontWeight: 700, display: "none" }}>Pare</span>
        </div>
        <nav style={{ display: "flex", gap: 4 }}>
          {["chat", "upload", "dashboard"].map((v) => (
            <button key={v} onClick={() => setView(v)}
              style={{ padding: "8px 20px", borderRadius: 6, border: "none", background: view === v ? BRAND : "transparent", color: view === v ? "#fff" : "#888", cursor: "pointer", fontSize: 16, fontWeight: 600, textTransform: "capitalize" }}>
              {v}
            </button>
          ))}
        </nav>
      </header>

      {/* Main content */}
      <main style={{ flex: 1, overflow: "auto" }}>
        {/* ── CHAT VIEW ── */}
        {view === "chat" && (
          <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
            <div style={{ flex: 1, overflow: "auto", padding: 25 }}>
              {messages.length === 0 && (
                <div style={{ textAlign: "center", marginTop: 80, color: "#555" }}>
                  <div style={{ fontSize: 25, fontWeight: 600, marginBottom: 10 }}>Ask me about food waste</div>
                  <div style={{ fontSize: 18, color: "#666" }}>
                    Try: "Why was waste high last week?" or "What should we change for Tuesday's menu?"
                  </div>
                </div>
              )}
              {messages.map((msg, i) => (
                <div key={i} style={{ marginBottom: 16, display: "flex", justifyContent: msg.role === "user" ? "flex-end" : "flex-start" }}>
                  <div style={{ maxWidth: "70%", padding: "14px 18px", borderRadius: 12, background: msg.role === "user" ? BRAND : "#282828", whiteSpace: "pre-wrap", fontSize: 18, lineHeight: 1.6 }}>
                    {msg.role === "assistant" ? cleanResponse(msg.content) : msg.content}
                    {msg.tools && msg.tools.length > 0 && (
                      <div style={{ marginTop: 8, fontSize: 14, color: "#777" }}>
                        Tools used: {msg.tools.join(", ")}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              {loading && (
                <div style={{ color: "#666", fontSize: 18, padding: "0 16px" }}>Analyzing...</div>
              )}
              <div ref={messagesEndRef} />
            </div>
            <div style={{ padding: "14px 25px", borderTop: "1px solid #2d2d2d", display: "flex", gap: 8 }}>
              <input value={input} onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && sendMessage()}
                placeholder="Ask about food waste patterns..."
                style={{ flex: 1, padding: "12px 18px", borderRadius: 8, border: "1px solid #444", background: "#252525", color: "#fff", fontSize: 18, outline: "none" }} />
              <button onClick={sendMessage} disabled={loading}
                style={{ padding: "12px 24px", borderRadius: 8, border: "none", background: BRAND, color: "#fff", cursor: "pointer", fontSize: 18, fontWeight: 600, opacity: loading ? 0.5 : 1 }}>
                Send
              </button>
            </div>
          </div>
        )}

        {/* ── UPLOAD VIEW ── */}
        {view === "upload" && (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100%", padding: 40 }}>
            <label style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", width: 440, height: 340, border: "2px dashed #444", borderRadius: 16, cursor: "pointer", transition: "border-color 0.2s" }}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => { e.preventDefault(); uploadPhoto(e.dataTransfer.files[0]); }}>
              <span style={{ fontSize: 20, fontWeight: 600, marginBottom: 10 }}>Upload plate photo</span>
              <span style={{ fontSize: 16, color: "#666" }}>Drag & drop or click to select</span>
              <input type="file" accept="image/*" capture="environment" style={{ display: "none" }}
                onChange={(e) => uploadPhoto(e.target.files[0])} />
            </label>
          </div>
        )}

        {/* ── DASHBOARD VIEW ── */}
        {view === "dashboard" && (
          <div style={{ padding: 28 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 24 }}>
              <h2 style={{ fontSize: 25, fontWeight: 700, margin: 0 }}>Waste Dashboard</h2>
              <div style={{ display: "flex", gap: 8 }}>
                <button onClick={clearData} disabled={loading}
                  style={{ padding: "10px 20px", borderRadius: 6, border: "1px solid #f59e0b", background: "transparent", color: "#f59e0b", cursor: "pointer", fontSize: 16, fontWeight: 600, opacity: loading ? 0.5 : 1 }}>
                  Reset to Minimal
                </button>
                <button onClick={restoreData} disabled={loading}
                  style={{ padding: "10px 20px", borderRadius: 6, border: `1px solid ${BRAND}`, background: "transparent", color: BRAND, cursor: "pointer", fontSize: 16, fontWeight: 600, opacity: loading ? 0.5 : 1 }}>
                  Restore Data
                </button>
              </div>
            </div>
            {!dashboardData ? (
              <div style={{ color: "#666", fontSize: 18 }}>Loading dashboard...</div>
            ) : (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 20 }}>
                <StatCard label="Total Records" value={dashboardData.total_records.toLocaleString()} />
                <StatCard label="Avg Waste" value={`${(dashboardData.avg_waste_pct * 100).toFixed(1)}%`} />
                <StatCard label="Total Waste" value={`${dashboardData.total_waste_kg.toLocaleString()} kg`} />
                <StatCard label="Total Waste Cost" value={`$${dashboardData.total_cost_usd.toLocaleString()}`} />
              </div>
            )}
            {correlations?.insights && (
              <div style={{ marginTop: 28 }}>
                <h3 style={{ fontSize: 19, fontWeight: 600, marginBottom: 14, color: "#999" }}>Key Trends & Correlations</h3>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 14 }}>
                  {correlations.insights.map((insight, idx) => (
                    <InsightCard key={idx} insight={insight} />
                  ))}
                </div>
              </div>
            )}
            {weeklySuggestions?.days && weeklySuggestions.days.length > 0 && (
              <div style={{ marginTop: 28 }}>
                <h3 style={{ fontSize: 19, fontWeight: 600, marginBottom: 14, color: "#999" }}>Weekly Menu Suggestions</h3>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(7, 1fr)", gap: 10, overflowX: "auto" }}>
                  {weeklySuggestions.days.map((day) => (
                    <WeekDayCard key={day.day} day={day} />
                  ))}
                </div>
              </div>
            )}
            {dashboardData?.top_waste_items && (
              <div style={{ marginTop: 28 }}>
                <h3 style={{ fontSize: 19, fontWeight: 600, marginBottom: 14, color: "#999" }}>Top Waste Items</h3>
                {Object.entries(dashboardData.top_waste_items).map(([item, pct]) => (
                  <div key={item} style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 10 }}>
                    <span style={{ width: 180, fontSize: 16, color: "#bbb" }}>{item.replace(/_/g, " ")}</span>
                    <div style={{ flex: 1, height: 24, background: "#282828", borderRadius: 4, overflow: "hidden" }}>
                      <div style={{ width: `${pct * 100}%`, height: "100%", background: pct > 0.3 ? "#ef4444" : pct > 0.2 ? "#f59e0b" : BRAND, borderRadius: 4 }} />
                    </div>
                    <span style={{ fontSize: 16, fontWeight: 600, width: 60, textAlign: "right" }}>{(pct * 100).toFixed(1)}%</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

function StatCard({ label, value }) {
  return (
    <div style={{ padding: 28, background: "#282828", borderRadius: 14, border: "1px solid #333", borderLeft: `4px solid ${BRAND}` }}>
      <div style={{ fontSize: 15, color: "#999", marginBottom: 6, fontWeight: 500, textTransform: "uppercase", letterSpacing: "0.05em" }}>{label}</div>
      <div style={{ fontSize: 32, fontWeight: 700 }}>{value}</div>
    </div>
  );
}

function WeekDayCard({ day }) {
  const typeConfig = {
    reduce: { icon: "\u2193", color: "#ef4444", bg: "#ef444415" },
    increase: { icon: "\u2191", color: BRAND, bg: "#278a4715" },
    info: { icon: "\u00B7", color: "#777", bg: "#77777715" },
  };
  return (
    <div style={{
      padding: 14,
      background: day.is_today ? "#1e2e1f" : "#282828",
      borderRadius: 10,
      border: day.is_today ? `1px solid ${BRAND}` : "1px solid #333",
      minWidth: 0,
      display: "flex",
      flexDirection: "column",
    }}>
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginBottom: 12 }}>
        <span style={{ fontSize: 16, fontWeight: 700, color: day.is_today ? BRAND_LIGHT : "#e0e0e0" }}>
          {day.day.slice(0, 3)}
        </span>
        <span style={{ fontSize: 14, color: "#666" }}>{day.date}</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8, flex: 1 }}>
        {day.suggestions.map((s, i) => {
          const cfg = typeConfig[s.type] || typeConfig.info;
          return (
            <div key={i} style={{ padding: "8px 10px", borderRadius: 6, background: cfg.bg, fontSize: 14, lineHeight: 1.4 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                <span style={{ color: cfg.color, fontWeight: 800, fontSize: 16 }}>{cfg.icon}</span>
                <span style={{ color: cfg.color, fontWeight: 600 }}>{s.text}</span>
              </div>
              {s.detail && (
                <div style={{ color: "#777", fontSize: 13, marginTop: 3, paddingLeft: 21 }}>{s.detail}</div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function InsightCard({ insight }) {
  const typeLabels = {
    weather: "W",
    temperature: "T",
    timing: "D",
    academic: "A",
    volume: "V"
  };
  const typeColors = {
    weather: "#3b82f6",
    temperature: "#f59e0b",
    timing: "#8b5cf6",
    academic: "#ec4899",
    volume: "#10b981"
  };
  const color = typeColors[insight.type] || "#555";
  return (
    <div style={{ padding: 20, background: "#282828", borderRadius: 10, border: "1px solid #333" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
        <span style={{ width: 30, height: 30, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", background: color + "30", color: color, fontSize: 14, fontWeight: 700 }}>
          {typeLabels[insight.type] || "?"}
        </span>
        <div style={{ fontSize: 16, fontWeight: 600, color: "#e0e0e0", flex: 1 }}>{insight.title}</div>
      </div>
      <div style={{ fontSize: 15, color: "#aaa", marginBottom: 10 }}>{insight.description}</div>
      <div style={{ display: "inline-block", fontSize: 14, fontWeight: 600, padding: "5px 10px", borderRadius: 5, background: color + "20", color: color }}>
        {insight.metric}
      </div>
    </div>
  );
}
