import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../shared/api";
import type { ChatMessage } from "../shared/types";
import type { ScreenParams } from "../shared/screen";
import type { ScreenId } from "../App";
import { Sprite, grandmasterGrid, grandmasterPalette } from "./sprites";
import "./game.css";

interface Props { screen: ScreenId; params: ScreenParams }

export default function AgentPanel({ screen, params }: Props) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [live, setLive] = useState<boolean | null>(null);
  const [error, setError] = useState("");
  const log = useRef<HTMLDivElement>(null);

  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight, behavior: "smooth" }); }, [messages, busy]);

  async function send(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    const history = messages.slice(-12);
    setMessages((old) => [...old, { role: "user", content: question }]);
    setInput(""); setBusy(true); setError("");
    try {
      const result = await api.gameAgent({
        screen, question, history,
        ...(params.conceptId ? { concept_id: params.conceptId } : {}),
        ...(params.assignmentId ? { assignment_id: params.assignmentId } : {}),
      });
      setLive(result.live);
      setMessages((old) => [...old, { role: "assistant", content: result.reply }]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not reach Einstein.");
    } finally { setBusy(false); }
  }

  function submit(e: FormEvent) { e.preventDefault(); void send(input); }

  return (
    <div className={`game-agent${open ? " open" : ""}`}>
      {open && <section className="game-agent-window" aria-label="Chat with Einstein">
        <header className="game-agent-head">
          <div className="game-agent-face"><Sprite grid={grandmasterGrid} palette={grandmasterPalette("wise")} size={42} /></div>
          <div><strong>Einstein</strong><div className="muted">Game guide · {screen}</div></div>
          <button className="ghost" onClick={() => setOpen(false)} aria-label="Close agent">×</button>
        </header>
        <div className="game-agent-log" ref={log} aria-live="polite">
          {messages.length === 0 && <div className="game-agent-welcome">
            <p>Ask me about your learning path, the concepts on this map, or what to try next.</p>
            <button className="ghost" onClick={() => void send("What should I focus on next?")}>What should I focus on?</button>
            <button className="ghost" onClick={() => void send("Explain one of my current knowledge gaps.")}>Explain a knowledge gap</button>
          </div>}
          {messages.map((m, i) => <div key={`${i}-${m.role}`} className={`game-agent-message ${m.role}`}>
            <b>{m.role === "user" ? "You" : "Einstein"}</b><p>{m.content}</p>
          </div>)}
          {busy && <div className="game-agent-thinking">Einstein is thinking…</div>}
          {error && <div className="game-agent-error">{error}</div>}
        </div>
        {live === false && <div className="game-agent-offline">Offline reply · check the backend LLM setup</div>}
        <form className="game-agent-form" onSubmit={submit}>
          <textarea value={input} onChange={(e) => setInput(e.target.value)} maxLength={2000} rows={2}
            placeholder="Ask your guide…" aria-label="Message Einstein" />
          <button disabled={busy || !input.trim()} type="submit">Send</button>
        </form>
      </section>}
      <button className="game-agent-launcher" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
        <Sprite grid={grandmasterGrid} palette={grandmasterPalette("idle")} size={42} />
        <span>{open ? "Close guide" : "Ask Einstein"}</span>
      </button>
    </div>
  );
}
