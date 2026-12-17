export type Receipt = { statement_id: string; transaction_count: number };

const api = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function uploadStatement(file: File): Promise<Receipt> {
  const body = new FormData();
  body.append("file", file);
  const response = await fetch(`${api}/upload`, { method: "POST", body });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "Upload failed. Try again.");
  }
  if (!data?.statement_id || !Number.isInteger(data.transaction_count)) {
    throw new Error("Unexpected upload receipt. Check the API.");
  }
  return data;
}
