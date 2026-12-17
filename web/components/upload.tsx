"use client";

import React, { useRef, useState } from "react";
import Review from "./review";
import Chat from "./chat";
import { PdfPasswordError, uploadStatement, type Receipt } from "../lib/statements";

export default function Upload() {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [locked, setLocked] = useState(false);
  const password = useRef<HTMLInputElement>(null);
  const [receipt, setReceipt] = useState<Receipt | null>(null);

  function choose(files: FileList | null) {
    if (busy || !files?.length) return;
    setFile(null);
    setLocked(false);
    setReceipt(null);
    const selected = files[0];
    if (files.length !== 1 || !/\.(csv|pdf)$/i.test(selected.name)) {
      setError("Choose one CSV or PDF file.");
    } else if (!selected.size || selected.size > 2 * 1024 * 1024) {
      setError("Choose a non-empty file up to 2 MiB.");
    } else {
      setError("");
      setFile(selected);
    }
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!file || busy) return;
    setBusy(true);
    setError("");
    try {
      const request = uploadStatement(file, password.current?.value);
      if (password.current) password.current.value = "";
      const result = await request;
      setLocked(false);
      setReceipt(result);
    } catch (problem) {
      if (problem instanceof PdfPasswordError) setLocked(true);
      setError(problem instanceof Error && !(problem instanceof TypeError)
        ? problem.message : "Could not reach the server. Check your connection and retry.");
    } finally {
      setBusy(false);
    }
  }

  if (receipt) {
    return <section className="workspace">
      <div className="toolbar">
      <h1 className="filename">{file?.name}</h1>
      <p>{receipt.transaction_count} {receipt.transaction_count === 1 ? "transaction" : "transactions"} processed.</p>
      <button onClick={() => { setReceipt(null); setFile(null); }}>Upload another statement</button>
      </div>
      <Review key={receipt.statement_id} id={receipt.statement_id} />
      <Chat id={receipt.statement_id} />
    </section>;
  }

  return <form className="upload" onSubmit={submit}>
    <h2>Upload statement</h2>
    <label className={dragging ? "drop active" : "drop"}
      onDragOver={event => { event.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={event => { event.preventDefault(); setDragging(false); choose(event.dataTransfer.files); }}>
      <input aria-label="Choose CSV or PDF file" disabled={busy} type="file" accept=".csv,text/csv,.pdf,application/pdf"
        onChange={event => { choose(event.target.files); event.target.value = ""; }} />
      <span className="symbol">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>
        </svg>
      </span>
      <strong className="filename">{file?.name ?? "Drop your CSV or PDF here"}</strong>
      <span>{file ? `${Math.ceil(file.size / 1024)} KB · ` : "or "}<u>{file ? "Change file" : "Browse files"}</u></span>
    </label>
    <div className="limits"><span>CSV or text-based PDF</span><span>Max. 2 MiB</span></div>
    {locked && <label className="password">PDF password
      <input ref={password} type="password" required disabled={busy} autoComplete="off" />
      <small>Used only to open this PDF. It won’t be saved.</small>
    </label>}
    {error && <p role="alert">{error}</p>}
    <button disabled={!file || busy}>{busy ? "Uploading…" : locked ? "Unlock and analyse" : "Analyse statement"}<span aria-hidden="true"> →</span></button>
    <p className="note">Your statement is processed by the local API. No file is sent to an AI model.</p>
  </form>;
}
