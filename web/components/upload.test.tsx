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
  fireEvent.change(screen.getByLabelText("Choose CSV or PDF file"), {
    target: { files: [file] },
  });
}

const csv = new File(["Date,Description,Amount\n01/10/2025,POS,-25"], "bank.csv");

it("requires a non-empty CSV or PDF within the size limit", () => {
  render(<Upload />);
  for (const file of [
    new File(["x"], "bank.xlsx"),
    new File([], "bank.csv"),
    new File([new Uint8Array(2097153)], "big.csv"),
  ]) {
    select(file);
    expect(screen.getByRole("alert")).toBeTruthy();
    expect(screen.queryByText("Analyse statement")).toBeNull();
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
  expect(screen.getByLabelText("Choose CSV or PDF file")).toBeTruthy();
});

it("keeps a dropped file selected after a server error and allows retry", async () => {
  const post = vi.fn()
    .mockResolvedValueOnce(Response.json({detail:"Line 3: invalid date"}, {status:422}))
    .mockRejectedValueOnce(new TypeError("network"));
  vi.stubGlobal("fetch", post);
  render(<Upload />);
  fireEvent.drop(screen.getByText("Drop your CSV or PDF here"), {dataTransfer: {files:[csv]}});
  fireEvent.click(screen.getByRole("button"));
  expect(await screen.findByText("Line 3: invalid date")).toBeTruthy();
  expect(screen.getByText("bank.csv")).toBeTruthy();
  fireEvent.click(screen.getByRole("button"));
  expect(await screen.findByText(/Could not reach/)).toBeTruthy();
});

it("clears the password after a failed attempt and never sends it with a new CSV", async () => {
  const post = vi.fn().mockImplementation(() => Promise.resolve(Response.json({
    detail: {code:"pdf_password",message:"Password required"}
  }, {status:422})));
  vi.stubGlobal("fetch",post);
  render(<Upload/>);
  select(new File(["%PDF-"],"statement.PDF"));
  fireEvent.click(screen.getByRole("button"));
  const password = await screen.findByLabelText(/PDF password/);
  expect(password.getAttribute("type")).toBe("password");
  fireEvent.change(password,{target:{value:" secret "}});
  fireEvent.click(screen.getByRole("button"));
  await screen.findByText("Password required");
  expect(post.mock.calls[1][1].body.get("password")).toBe(" secret ");
  expect((password as HTMLInputElement).value).toBe("");
  select(csv);
  expect(screen.queryByLabelText(/PDF password/)).toBeNull();
  post.mockResolvedValueOnce(Response.json({detail:"CSV error"},{status:422}));
  fireEvent.click(screen.getByRole("button"));
  await screen.findByText("CSV error");
  expect(post.mock.calls[2][1].body.has("password")).toBe(false);
});

it("runs the sample through the upload API", async () => {
  const post = vi.fn().mockResolvedValue(Response.json({detail:"Sample error"},{status:422}));
  vi.stubGlobal("fetch",post);
  render(<Upload/>);
  fireEvent.click(screen.getByText("Try a sample statement"));
  expect(await screen.findByText("Sample error")).toBeTruthy();
  expect(post.mock.calls[0][1].body.get("file").name).toContain("Sample.csv");
});
