"use client";

import React, { useEffect, useRef, useState } from "react";
import { askStatement, type Answer } from "../lib/statements";

type Turn = Answer & { question: string };

export default function Chat({id}: {id: string}) {
  return <Conversation key={id} id={id} />;
}

function Conversation({id}: {id: string}) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const current = useRef<AbortController | null>(null);

  useEffect(() => () => current.current?.abort(), []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || current.current) return;
    const controller = new AbortController();
    current.current = controller;
    setPending(true);
    setError("");
    try {
      const {answer, status, retries} = await askStatement(id, question, controller.signal);
      if (controller.signal.aborted) return;
      setTurns(previous => [...previous, {question, answer, status, retries}]);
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

  return <section className="ledger chat">
    <h2>Ask about this statement</h2>
    <p>Each question stands alone. Your question goes to the configured AI provider. Leave out account details.</p>
    <div role="log" aria-label="Statement answers">
      {turns.map((turn, i) => <article key={i}>
        <strong>{turn.question}</strong>
        <p>{turn.answer}</p>
        {turn.status === "clarify" && <small>Edit your question below to include the missing detail.</small>}
        {turn.retries > 0 && <small>Query retries · {turn.retries}</small>}
      </article>)}
    </div>
    {error && <p role="alert">{error}</p>}
    {pending && <p role="status">Checking your statement…</p>}
    <form onSubmit={submit} className="toolbar">
      <input aria-label="Statement question" maxLength={1000} value={draft}
        placeholder="How much did I spend on transport?"
        onChange={event => setDraft(event.target.value)} disabled={pending} />
      <button disabled={!draft.trim() || pending}>{error ? "Retry question" : "Ask"}</button>
    </form>
  </section>;
}
