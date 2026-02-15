import { useState, useEffect, useRef } from "react";

const API_URL = import.meta.env.VITE_API_URL || "";

export default function App() {
  const [view, setView] = useState("chat"); // "chat" | "dashboard" | "upload"
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [dashboardData, setDashboardData] = useState(null);
  const messagesEndRef = useRef(null);

  // Auto-scroll chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Load dashboard data
  useEffect(() => {
    if (view === "dashboard" && !dashboardData) {
      fetch(`${API_URL}/api/dashboard/summary`)
        .then((r) => r.json())
        .then(setDashboardData)
        .catch(console.error);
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
    formData.append("meal_period", "lunch");
    formData.append("station", "unknown");

    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/api/plates/upload`, {
        method: "POST",
        body: formData,
      });
      const data = await res.json();
      // Add result as a chat message
      const summary = data.items
        .map((i) => `${i.item}: ${i.pct_remaining}% remaining (${i.risk_level} risk)`)
        .join("\n");
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `📸 Plate analyzed!\n\n${summary}\n\nEstimated waste: ${data.summary.estimated_waste_g}g` },
      ]);
      setView("chat");
    } catch (err) {
      console.error(err);
    }
    setLoading(false);
  };

  return (
    <div style={{ height: "100vh", display: "flex", flexDirection: "column", background: "#0a0a0a", color: "#e0e0e0", fontFamily: "system-ui, -apple-system, sans-serif" }}>
      {/* Header */}
      <header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "12px 20px", borderBottom: "1px solid #1a1a1a" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ fontSize: 24 }}>🍽️</span>
          <span style={{ fontSize: 18, fontWeight: 700 }}>PlateIQ</span>
        </div>
        <nav style={{ display: "flex", gap: 4 }}>
          {["chat", "upload", "dashboard"].map((v) => (
            <button key={v} onClick={() => setView(v)}
              style={{ padding: "6px 16px", borderRadius: 6, border: "none", background: view === v ? "#fff" : "transparent", color: view === v ? "#000" : "#888", cursor: "pointer", fontSize: 13, fontWeight: 600, textTransform: "capitalize" }}>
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
            <div style={{ flex: 1, overflow: "auto", padding: 20 }}>
              {messages.length === 0 && (
                <div style={{ textAlign: "center", marginTop: 80, color: "#444" }}>
                  <div style={{ fontSize: 48, marginBottom: 16 }}>🍽️</div>
                  <div style={{ fontSize: 20, fontWeight: 600, marginBottom: 8 }}>Ask me about food waste</div>
                  <div style={{ fontSize: 14, color: "#555" }}>
                    Try: "Why was waste high last week?" or "What should we change for Tuesday's menu?"
                  </div>
                </div>
              )}
              {messages.map((msg, i) => (
                <div key={i} style={{ marginBottom: 16, display: "flex", justifyContent: msg.role === "user" ? "flex-end" : "flex-start" }}>
                  <div style={{ maxWidth: "70%", padding: "12px 16px", borderRadius: 12, background: msg.role === "user" ? "#2563eb" : "#1a1a1a", whiteSpace: "pre-wrap", fontSize: 14, lineHeight: 1.6 }}>
                    {msg.content}
                    {msg.tools && msg.tools.length > 0 && (
                      <div style={{ marginTop: 8, fontSize: 11, color: "#666" }}>
                        Tools used: {msg.tools.join(", ")}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              {loading && (
                <div style={{ color: "#555", fontSize: 14, padding: "0 16px" }}>Analyzing...</div>
              )}
              <div ref={messagesEndRef} />
            </div>
            <div style={{ padding: "12px 20px", borderTop: "1px solid #1a1a1a", display: "flex", gap: 8 }}>
              <input value={input} onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && sendMessage()}
                placeholder="Ask about food waste patterns..."
                style={{ flex: 1, padding: "10px 16px", borderRadius: 8, border: "1px solid #333", background: "#111", color: "#fff", fontSize: 14, outline: "none" }} />
              <button onClick={sendMessage} disabled={loading}
                style={{ padding: "10px 20px", borderRadius: 8, border: "none", background: "#2563eb", color: "#fff", cursor: "pointer", fontSize: 14, fontWeight: 600, opacity: loading ? 0.5 : 1 }}>
                Send
              </button>
            </div>
          </div>
        )}

        {/* ── UPLOAD VIEW ── */}
        {view === "upload" && (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100%", padding: 40 }}>
            <label style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", width: 400, height: 300, border: "2px dashed #333", borderRadius: 16, cursor: "pointer", transition: "border-color 0.2s" }}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => { e.preventDefault(); uploadPhoto(e.dataTransfer.files[0]); }}>
              <span style={{ fontSize: 48, marginBottom: 16 }}>📸</span>
              <span style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>Upload plate photo</span>
              <span style={{ fontSize: 13, color: "#555" }}>Drag & drop or click to select</span>
              <input type="file" accept="image/*" capture="environment" style={{ display: "none" }}
                onChange={(e) => uploadPhoto(e.target.files[0])} />
            </label>
          </div>
        )}

        {/* ── DASHBOARD VIEW ── */}
        {view === "dashboard" && (
          <div style={{ padding: 24 }}>
            <h2 style={{ fontSize: 20, fontWeight: 700, marginBottom: 20 }}>Waste Dashboard</h2>
            {!dashboardData ? (
              <div style={{ color: "#555" }}>Loading dashboard...</div>
            ) : (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 16 }}>
                <StatCard label="Total Records" value={dashboardData.total_records.toLocaleString()} />
                <StatCard label="Avg Waste" value={`${(dashboardData.avg_waste_pct * 100).toFixed(1)}%`} />
                <StatCard label="Total Waste" value={`${dashboardData.total_waste_kg.toLocaleString()} kg`} />
                <StatCard label="Total Cost" value={`$${dashboardData.total_cost_usd.toLocaleString()}`} />
              </div>
            )}
            {dashboardData?.top_waste_items && (
              <div style={{ marginTop: 24 }}>
                <h3 style={{ fontSize: 15, fontWeight: 600, marginBottom: 12, color: "#888" }}>Top Waste Items</h3>
                {Object.entries(dashboardData.top_waste_items).map(([item, pct]) => (
                  <div key={item} style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 8 }}>
                    <span style={{ width: 160, fontSize: 13, color: "#aaa" }}>{item.replace(/_/g, " ")}</span>
                    <div style={{ flex: 1, height: 20, background: "#1a1a1a", borderRadius: 4, overflow: "hidden" }}>
                      <div style={{ width: `${pct * 100}%`, height: "100%", background: pct > 0.3 ? "#ef4444" : pct > 0.2 ? "#f59e0b" : "#22c55e", borderRadius: 4 }} />
                    </div>
                    <span style={{ fontSize: 13, fontWeight: 600, width: 50, textAlign: "right" }}>{(pct * 100).toFixed(1)}%</span>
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
    <div style={{ padding: 20, background: "#111", borderRadius: 12, border: "1px solid #1a1a1a" }}>
      <div style={{ fontSize: 12, color: "#555", marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: 24, fontWeight: 700 }}>{value}</div>
    </div>
  );
}
