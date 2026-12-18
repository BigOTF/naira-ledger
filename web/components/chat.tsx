"use client";

import React, { useEffect, useRef, useState } from "react";
import { Sparkles, ArrowUpRight, X } from "lucide-react";
import {Bars} from "./dashboard";
import { askStatement, type Answer } from "../lib/statements";

type Turn = Answer & { question: string };

export default function Chat({id}: {id: string}) {
  return <Conversation key={id} id={id} />;
}

function Reply({text}: {text: string}) {
  return text.split("\n\n").map((block, i) => {
    const [headline, ...fields] = block.split("\n");
    return <div className="reply" key={i}>
      <p>{headline}</p>
      {fields.length > 0 && <dl>{fields.map((field,j) => {
        const separator = field.indexOf(": ");
        return <div key={j}>
          <dt>{separator < 0 ? "" : field.slice(0,separator)}</dt>
          <dd>{separator < 0 ? field : field.slice(separator+2)}</dd>
        </div>;
      })}</dl>}
    </div>;
  });
}

function Conversation({id}: {id: string}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const current = useRef<AbortController | null>(null);

  useEffect(() => () => current.current?.abort(), []);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [turns, pending]);

  function openChat() {
    dialog.current?.showModal();
    input.current?.focus();
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || current.current) return;
    const controller = new AbortController();
    current.current = controller;
    setPending(true);
    setError("");
    try {
      const {answer, status, retries,chart,usage} = await askStatement(id, question, controller.signal);
      if (controller.signal.aborted) return;
      setTurns(previous => [...previous.slice(-1), {question, answer, status, retries,chart,usage}]);
      if (status === "answered") setDraft("");
    } catch (problem) {
      if (!controller.signal.aborted) {
        setError(problem instanceof Error && !(problem instanceof TypeError)
          ? problem.message : "Could not reach the API. Please try again.");
      }
    } finally {
      current.current = null;
      if (!controller.signal.aborted) setPending(false);
    }
  }

  return <>
    <button className="chat-launch primary" aria-haspopup="dialog" onClick={openChat}><Sparkles/>Ask your statement</button>
    <dialog ref={dialog} className="chat" aria-labelledby="chat-title"
      onClick={e => { if (e.target === dialog.current) dialog.current?.close(); }}>
      <section>
      <div className="chat-heading">
        <h2 id="chat-title"><Sparkles/>Ask your statement</h2>
        <button aria-label="Close chat" onClick={() => dialog.current?.close()}><X/></button>
      </div>
    {(!turns.length || process.env.NEXT_PUBLIC_BUNDLED==="1") && !pending && <div className="suggestions">
      {["How much did I spend on transport?", "What was my largest debit?", "How much did I pay in fees?", "Chart my spending by category"].map(q =>
        <button type="button" key={q} onClick={() => {setDraft(q); setError(""); input.current?.focus();}}>{q}<ArrowUpRight/></button>)}
    </div>}
    <div ref={log} role="log" aria-label="Statement answers">
      {turns.map((turn, i) => <article key={i}>
        <strong>{turn.question}</strong>
        <Reply text={turn.answer}/>
        {!!turn.chart?.length && <Bars points={turn.chart.map(([key,value])=>[key,BigInt(value)])}/>}
        {turn.status === "clarify" && <small>Edit your question below to include the missing detail.</small>}

      </article>)}
    </div>
    {error && <p role="alert">{error}</p>}
    {pending && <p role="status">Checking your statement…</p>}
    <form onSubmit={submit} className="toolbar">
      <input ref={input} aria-label="Statement question" maxLength={320} value={draft}
        placeholder="Ask a question…"
        onChange={event => setDraft(event.target.value)} disabled={pending} />
      <button disabled={!draft.trim() || pending}>{error ? "Retry question" : "Ask"}</button>
    </form>
    <Allowance usage={turns.at(-1)?.usage}/>
    <small>Keep account numbers and passwords out of chat. Up to three recent questions may be shared with AI services. Check answers against your statement.</small>
    </section>
    </dialog>
  </>;
}

function Allowance({usage}:{usage:Answer["usage"]}){
  if(!usage?.limit) return null;
  const percent=Math.floor(100*usage.remaining/usage.limit);
  return <small>Daily chat allowance remaining · {percent===0&&usage.remaining>0?"<1":percent}%</small>;
}
