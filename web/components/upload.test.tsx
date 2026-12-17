// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import Upload from "./upload";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function select(file: File) {
  fireEvent.change(screen.getByLabelText("Choose CSV file"), {
    target: { files: [file] },
  });
}

const csv = new File(["Date,Description,Amount\n01/10/2025,POS,-25"], "bank.csv");

it("requires a non-empty CSV within the size limit", () => {
  render(<Upload />);
  for (const file of [
    new File(["x"], "bank.pdf"),
    new File([], "bank.csv"),
    new File([new Uint8Array(2097153)], "big.csv"),
  ]) {
    select(file);
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(screen.getByRole("button").hasAttribute("disabled")).toBe(true);
  }
});

it("posts the file and displays the receipt", async () => {
  const post = vi.fn().mockResolvedValue(Response.json({ statement_id: "abc", transaction_count: 6 }));
  vi.stubGlobal("fetch", post);
  render(<Upload />);
  select(csv);
  fireEvent.click(screen.getByRole("button"));
  expect(await screen.findByText("6 transactions processed.")).toBeTruthy();
  const [url, request] = post.mock.calls[0];
  expect(url).toMatch(/\/upload$/);
  expect(request.method).toBe("POST");
  expect(request.body.get("file").name).toBe("bank.csv");
  fireEvent.click(screen.getByText("Upload another statement"));
  expect(screen.getByLabelText("Choose CSV file")).toBeTruthy();
});

it("keeps a dropped file selected after a server error and allows retry", async () => {
  const post = vi.fn()
    .mockResolvedValueOnce(Response.json({detail:"Line 3: invalid date"}, {status:422}))
    .mockRejectedValueOnce(new TypeError("network"));
  vi.stubGlobal("fetch", post);
  render(<Upload />);
  fireEvent.drop(screen.getByText("Drop your CSV here"), {dataTransfer: {files:[csv]}});
  fireEvent.click(screen.getByRole("button"));
  expect(await screen.findByText("Line 3: invalid date")).toBeTruthy();
  expect(screen.getByText("bank.csv")).toBeTruthy();
  fireEvent.click(screen.getByRole("button"));
  expect(await screen.findByText(/Could not reach/)).toBeTruthy();
});
