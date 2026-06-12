"use client";
import { useState, useRef, useEffect } from "react";
import { Award, Loader2, Send, Sparkles, Wrench } from "lucide-react";

type Msg = { role: "user" | "assistant"; content: string; toolCalls?: { tool: string; summary: string }[] };

export function CopilotChat() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    setMsgs((m) => [...m, { role: "user", content: text }]);
    setBusy(true);
    try {
      const res = await fetch("/api/chat", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ message: text, sessionId }),
      });
      const j = await res.json();
      if (!res.ok) throw new Error(j.detail ?? "Chat failed");
      setSessionId(j.sessionId);
      setMsgs((m) => [...m, { role: "assistant", content: j.reply, toolCalls: j.toolCalls }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: "assistant", content: e instanceof Error ? e.message : "Error" }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex h-[calc(100vh-220px)] flex-col">
      <div className="flex-1 space-y-4 overflow-y-auto pb-4">
        {msgs.length === 0 ? (
          <div className="mt-10 text-center text-sm text-neutral-400">
            <Sparkles className="mx-auto mb-2 h-6 w-6 text-brand-300" />
            Ask about your team, search past meetings, or record a private note.
            <div className="mt-3 flex flex-wrap justify-center gap-2">
              {["How is my team doing this month?", "What blockers came up in standups?",
                "Note that Shivam missed the deadline"].map((s) => (
                <button key={s} onClick={() => setInput(s)}
                  className="rounded-full border border-line px-3 py-1 text-xs text-neutral-500 hover:bg-neutral-50">{s}</button>
              ))}
            </div>
          </div>
        ) : null}
        {msgs.map((m, i) => (
          <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
            <div className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm ${m.role === "user" ? "bg-brand-600 text-white" : "border border-line bg-white"}`}>
              {m.toolCalls && m.toolCalls.length > 0 ? (
                <div className="mb-2 space-y-1">
                  {m.toolCalls.map((tc, j) => (
                    <div key={j} className="inline-flex items-center gap-1.5 rounded-md bg-brand-50 px-2 py-1 text-[11px] font-medium text-brand-700">
                      {tc.tool === "award_badge" ? <Award className="h-3 w-3" /> : <Wrench className="h-3 w-3" />} {tc.summary}
                    </div>
                  ))}
                </div>
              ) : null}
              <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
            </div>
          </div>
        ))}
        {busy ? <div className="flex justify-start"><div className="rounded-2xl border border-line bg-white px-4 py-2.5"><Loader2 className="h-4 w-4 animate-spin text-neutral-400" /></div></div> : null}
        <div ref={endRef} />
      </div>
      <div className="flex items-end gap-2 border-t border-line pt-3">
        <textarea value={input} onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
          rows={1} placeholder="Ask your copilot…" className="input flex-1 resize-none text-sm" />
        <button onClick={send} disabled={busy || !input.trim()} className="btn-primary px-3 py-2">
          <Send className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
