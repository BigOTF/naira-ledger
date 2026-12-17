"use client";

import React, { useState } from "react";
import Review from "./review";
import Chat from "./chat";
import { uploadStatement, type Receipt } from "../lib/statements";

export default function Upload() {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState<Receipt | null>(null);

  function choose(files: FileList | null) {
    if (busy || !files?.length) return;
    setFile(null);
    setReceipt(null);
    const selected = files[0];
    if (files.length !== 1 || !/\.csv$/i.test(selected.name)) {
      setError("Choose one CSV file.");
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
      const result = await uploadStatement(file);
      setReceipt(result);
    } catch (problem) {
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
      <input aria-label="Choose CSV file" disabled={busy} type="file" accept=".csv,text/csv"
        onChange={event => { choose(event.target.files); event.target.value = ""; }} />
      <span className="symbol">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>
        </svg>
      </span>
      <strong className="filename">{file?.name ?? "Drop your CSV here"}</strong>
      <span>{file ? `${Math.ceil(file.size / 1024)} KB · ` : "or "}<u>{file ? "Change file" : "Browse files"}</u></span>
    </label>
    <div className="limits"><span>CSV only</span><span>Max. 2 MiB</span></div>
    {error && <p role="alert">{error}</p>}
    <button disabled={!file || busy}>{busy ? "Uploading…" : "Analyse statement"}<span aria-hidden="true"> →</span></button>
    <p className="note">Your CSV is processed by the local API. No file is sent to an AI model.</p>
  </form>;
}
