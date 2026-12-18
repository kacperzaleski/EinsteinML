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
  useEffect(() => {
    api.courses().then((cs) => { const all = cs.flatMap((c) => c.assignments); setAssignments(all); setAid(all.find((a) => a.id === params.assignmentId)?.id ?? all[0]?.id ?? ""); });
  }, []);
  const send = async () => {
    const r = await api.tutor({ assignment_id: aid, message: msg, history, mode });
    setHistory([...history, { role: "user", content: msg }, { role: "assistant", content: r.reply }]);
    setMsg("");
  };
  return (
    <>
    <div className="panel">
      <select value={aid} onChange={(e) => { setAid(e.target.value); setHistory([]); }}>
        {assignments.map((a) => <option key={a.id} value={a.id}>{a.title}</option>)}
      </select>{" "}
      <select value={mode} onChange={(e) => setMode(e.target.value as TutorRequest["mode"])}>
        <option value="teach">teach</option><option value="hint">hint</option><option value="solution">solution</option>
      </select>
      {history.map((m, i) => (
        m.role === "user"
          ? <p key={i} style={{ whiteSpace: "pre-wrap" }}><b>You:</b> {m.content}</p>
          : <div key={i} className="chat-line"><Sprite grid={grandmasterGrid} palette={grandmasterPalette("wise")} size={32} />
              <p style={{ whiteSpace: "pre-wrap", margin: 0 }}><b>Grandmaster:</b> {m.content}</p></div>
      ))}
      <textarea rows={3} style={{ width: "100%" }} value={msg} onChange={(e) => setMsg(e.target.value)} />
      <button disabled={!msg || !aid} onClick={send}>Send</button>
    </div>
    <Mentor screen="tutor" navigate={navigate} />
    </>
  );
}
