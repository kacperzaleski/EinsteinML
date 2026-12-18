// Owner: B. Socratic tutor per assignment (teach / hint / solution).
import { useEffect, useState } from "react";
import { api } from "../shared/api";
import type { Assignment, ChatMessage, TutorRequest } from "../shared/types";
import type { ScreenProps } from "../shared/screen";
import Mentor from "./Mentor";
import { Sprite, grandmasterGrid, grandmasterPalette } from "./sprites";

export default function TutorScreen({ params, navigate }: ScreenProps) {
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [aid, setAid] = useState("");
  const [history, setHistory] = useState<ChatMessage[]>([]);
  const [msg, setMsg] = useState("");
  const [mode, setMode] = useState<TutorRequest["mode"]>("teach");
  const [attempts, setAttempts] = useState(0);
  const [sending, setSending] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => {
    api.courses().then((cs) => { const all = cs.flatMap((c) => c.assignments); setAssignments(all); setAid(all.find((a) => a.id === params.assignmentId)?.id ?? all[0]?.id ?? ""); });
  }, []);
  useEffect(() => {
    if (!aid) { setAttempts(0); return; }
    let active = true;
    fetch(`/api/tutor/status/${aid}`).then(async (r) => {
      if (!r.ok) throw new Error(await r.text());
      return r.json() as Promise<{ attempts: number }>;
    }).then((status) => { if (active) setAttempts(status.attempts); })
      .catch(() => { if (active) setAttempts(0); });
    return () => { active = false; };
  }, [aid]);
  const send = async () => {
    if (!msg.trim() || !aid || sending) return;
    const userMessage = msg.trim();
    const pending = [...history, { role: "user" as const, content: userMessage }, { role: "assistant" as const, content: "" }];
    setSending(true);
    setErr("");
    let reply = "";
    let accepted = false;
    try {
      const response = await fetch("/api/tutor/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assignment_id: aid, message: userMessage, history, mode }),
      });
      if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
      accepted = true;
      setHistory(pending);
      if (mode !== "solution") setAttempts((n) => n + 1);
      if (!response.body) throw new Error("Streaming is unavailable in this browser.");
      setMsg("");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      while (true) {
        const { value, done } = await reader.read();
        reply += decoder.decode(value, { stream: !done });
        setHistory([...history, { role: "user", content: userMessage }, { role: "assistant", content: reply }]);
        if (done) break;
      }
    } catch (e) {
      setErr(String(e));
      if (accepted && !reply) setHistory([...history, { role: "user", content: userMessage }, { role: "assistant", content: "I couldn't finish that reply. Please try again." }]);
    } finally {
      setSending(false);
    }
  };
  const solutionUnlocked = attempts >= 2;
  return (
    <>
    <div className="panel">
      <select value={aid} disabled={sending} onChange={(e) => { setAid(e.target.value); setHistory([]); setMode("teach"); }}>
        {assignments.map((a) => <option key={a.id} value={a.id}>{a.title}</option>)}
      </select>{" "}
      <select value={mode} disabled={sending} onChange={(e) => setMode(e.target.value as TutorRequest["mode"])}>
        <option value="teach">teach</option><option value="hint">hint</option>
        <option value="solution" disabled={!solutionUnlocked}>solution {!solutionUnlocked ? "(unlock after two attempts)" : ""}</option>
      </select>
      {history.map((m, i) => (
        m.role === "user"
          ? <p key={i} style={{ whiteSpace: "pre-wrap" }}><b>You:</b> {m.content}</p>
          : <div key={i} className="chat-line"><Sprite grid={grandmasterGrid} palette={grandmasterPalette("wise")} size={32} />
              <p style={{ whiteSpace: "pre-wrap", margin: 0 }}><b>Einstein:</b> {m.content}</p></div>
      ))}
      <textarea rows={3} style={{ width: "100%" }} value={msg} onChange={(e) => setMsg(e.target.value)} disabled={sending} />
      <button disabled={!msg.trim() || !aid || sending} onClick={send}>{sending ? "Einstein is replying…" : "Send"}</button>
      {err && <p className="small" style={{ color: "var(--warn)" }}>{err}</p>}
    </div>
    <Mentor screen="tutor" navigate={navigate} />
    </>
  );
}
