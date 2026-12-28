import { parse } from "lossless-json";

export type Receipt = { statement_id: string; transaction_count: number };

const api = process.env.NEXT_PUBLIC_PROXY === "1" ? "/api" : process.env.NEXT_PUBLIC_BUNDLED==="1" ? "" : process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Saved=Receipt & {first:string;last:string;expires:number|null};

function authorized(url:string,options:RequestInit={}){
  const headers=new Headers(options.headers);
  let token=sessionStorage.getItem("ledger-guest");
  if(!token){
    token="guest-"+Array.from(crypto.getRandomValues(new Uint8Array(32)),v=>v.toString(16).padStart(2,"0")).join("");
    sessionStorage.setItem("ledger-guest",token);
  }
  headers.set("Authorization","Bearer "+token);
  headers.set("X-Ledger","1");
  return fetch(url,{...options,headers,credentials:"include",cache:"no-store"});
}

export async function accountRequest(path:string,data?:object){
  const response=await authorized(api+path,data?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)}:{});
  if(response.status===429) throw new Error("Too many attempts. Try again in ten minutes.");
  if(!response.ok) throw new Error("Account request failed");
  return response.json();
}

export type Answer = {
  usage?: {limit:number;remaining:number};
  chart?: [string,string][];
  answer: string;
  status: "answered" | "clarify" | "failed";
  retries: number;
};

export async function askStatement(id: string, question: string, signal: AbortSignal): Promise<Answer> {
  const response = await authorized(api + "/ask", {
    method: "POST", signal,
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({statement_id: id, question}),
  });
  const data = await response.json().catch(() => null);
  if(response.status===503) throw new Error("Chat is temporarily unavailable. You can still review your transactions.");
  if(response.status===429) throw new Error("Your daily chat allowance is used up. Try again after midnight UTC.");
  if (!response.ok || typeof data?.answer !== "string") {
    throw new Error(typeof data?.detail === "string" ? data.detail : "Question failed. Please try again.");
  }
  return data;
}

export async function correctCategory(statement_id:string,transaction_id:number,category:string){
  const result=await authorized(api+"/category",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({statement_id,transaction_id,category})});
  if(!result.ok) throw new Error("Category update failed");
}

export async function privacy(statement_id:string,action:"delete"|"schedule",days=0){
  const response=await authorized(api+"/privacy",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({statement_id,action,days})});
  if(!response.ok) throw new Error("Privacy update failed");
}

export async function downloadReport(id:string,kind:"pdf"|"xlsx"){
  const response=await authorized(api+"/report?statement_id="+encodeURIComponent(id)+"&kind="+kind);
  if(!response.ok) throw new Error("Report unavailable");
  const link=document.createElement("a");
  link.href=URL.createObjectURL(await response.blob());
  link.download="statement-"+id.slice(0,6)+"."+kind;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}

export class PdfPasswordError extends Error {}

export async function uploadStatement(file: File, password?: string): Promise<Receipt> {
  const body = new FormData();
  body.append("file", file);
  if (password) body.append("password", password);
  const response = await authorized(`${api}/upload`, { method: "POST", body });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (data?.detail?.code === "pdf_password") {
      throw new PdfPasswordError(data.detail.message);
    }
    throw new Error(typeof data?.detail === "string" ? data.detail : "Upload failed. Try again.");
  }
  if (!data?.statement_id || !Number.isInteger(data.transaction_count)) {
    throw new Error("Unexpected upload receipt. Check the API.");
  }
  return data;
}

export type Transaction = {
  id: number; description: string; date: string; category: string;
  direction: "debit" | "credit"; amount_kobo: bigint; balance_kobo: bigint | null;
};
type Flag = { transaction_id: number; kind: string; reason: string };

async function get(path: string, signal: AbortSignal) {
  const response = await authorized(api + path, {signal, cache: "no-store"});
  if (!response.ok) throw new Error("Statement unavailable");
  return response.text();
}

export async function loadReview(id: string, signal: AbortSignal) {
  const query = "?statement_id=" + encodeURIComponent(id);
  const rows: Transaction[] = [];
  for (;;) {
    const text = await get("/transactions" + query + "&limit=200&offset=" + rows.length, signal);
    const page = parse(text, (key, value) =>
      key.endsWith("_kobo") && value !== null ? BigInt(String(value)) : value,
      raw => raw.length > 15 ? BigInt(raw) : Number(raw)
    ) as { items: Transaction[]; total: number };
    rows.push(...page.items);
    if (rows.length >= page.total) break;
    if (!page.items.length) throw new Error("Incomplete statement");
  }
  const flags: Flag[] = JSON.parse(await get("/flags" + query, signal));
  return {rows, flags};
}

export function money(value: bigint) {
  const n = value < 0 ? -value : value;
  return (value < 0 ? "−" : "") + "₦" + (n / BigInt(100)).toLocaleString("en-NG")
    + "." + String(n % BigInt(100)).padStart(2, "0");
}
