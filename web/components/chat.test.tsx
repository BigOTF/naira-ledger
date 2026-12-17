// @vitest-environment jsdom
import React from "react";
import {act, cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, expect, it, vi} from "vitest";
import Chat from "./chat";

afterEach(() => {cleanup(); vi.unstubAllGlobals();});
function openChat() {
  const modal = document.querySelector("dialog")!;
  modal.showModal = () => modal.setAttribute("open","");
  modal.close = () => modal.removeAttribute("open");
  fireEvent.click(screen.getByText("Ask your statement", {selector:"button"}));
}
const ask = () => fireEvent.click(screen.getByRole("button", {name:/^(Ask|Retry question)$/}));
const type = (value: string) => fireEvent.change(screen.getByRole("textbox"), {target:{value}});

it.each([[9100,"37%"],[0,"0%"]])("shows remaining allowance for %i",async(remaining,label)=>{
  vi.stubGlobal("fetch",vi.fn().mockResolvedValue(Response.json({answer:"Totals",status:"answered",
    usage:{providers:["groq"],cached:true,reserved:0,remaining,limit:24000}})));
  render(<Chat id="one"/>);openChat();type("Repeat");ask();
  expect(await screen.findByText("Daily chat allowance remaining · "+label)).toBeTruthy();
  expect(screen.queryByText(/groq|SQL|units used/i)).toBeNull();
});

it("keeps provider errors out of the conversation",async()=>{
  vi.stubGlobal("fetch",vi.fn().mockResolvedValue(Response.json({detail:"GROQ_API_KEY"},{status:503})));
  render(<Chat id="one"/>);openChat();type("Repeat");ask();
  expect(await screen.findByText(/Chat is temporarily unavailable/)).toBeTruthy();
  expect(screen.queryByText(/groq/i)).toBeNull();
});

it("selects exact chart values",async()=>{
  vi.stubGlobal("fetch",vi.fn().mockResolvedValue(Response.json({answer:"Totals",status:"answered",chart:[["food","123"],["fees","10"]]})));
  render(<Chat id="one"/>); openChat(); type("Chart expenses"); ask();
  fireEvent.click(await screen.findByRole("button",{name:"food ₦1.23"}));
  expect(screen.getByText("food · ₦1.23")).toBeTruthy();
});

it("submits the selected ID and trimmed question and shows the answer", async () => {
  const post = vi.fn().mockResolvedValue(Response.json({answer:"₦3,000.00",status:"answered",retries:1}));
  vi.stubGlobal("fetch",post);
  render(<Chat id="one"/>); openChat();
  type("  "); ask();
  expect(post).not.toHaveBeenCalled();
  type(" Transport? "); ask();
  expect(screen.getByRole("status")).toBeTruthy();
  expect(await screen.findByText("₦3,000.00")).toBeTruthy();
  expect(JSON.parse(post.mock.calls[0][1].body)).toEqual({statement_id:"one",question:"Transport?"});
});

it("preserves a question for retry and clarification", async () => {
  vi.stubGlobal("fetch",vi.fn().mockResolvedValueOnce(Response.json({detail:"Offline"},{status:503}))
    .mockResolvedValueOnce(Response.json({answer:"Which year?",status:"clarify",retries:0})));
  render(<Chat id="one"/>); openChat();
  type("October?"); ask();
  expect(await screen.findByText(/Chat is temporarily unavailable/)).toBeTruthy();
  ask();
  expect(await screen.findByText("Which year?")).toBeTruthy();
  expect(screen.getByDisplayValue("October?")).toBeTruthy();
});

it("aborts stale requests and clears history when switching", async () => {
  let finish!: (value: Response) => void;
  const post = vi.fn().mockResolvedValueOnce(Response.json({answer:"First",status:"answered",retries:0}))
    .mockReturnValueOnce(new Promise<Response>(resolve => {finish = resolve;}));
  vi.stubGlobal("fetch",post);
  const view = render(<Chat id="one"/>); openChat();
  type("A"); ask();
  await screen.findByText("First");
  type("B"); ask();
  view.rerender(<Chat id="two"/>); openChat();
  expect(post.mock.calls[1][1].signal.aborted).toBe(true);
  await act(async () => finish(Response.json({answer:"Late",status:"answered",retries:0})));
  expect(screen.queryByText(/First|Late/)).toBeNull();
});

it("prepares a suggested question without sending it", () => {
  render(<Chat id="one"/>); openChat();
  fireEvent.click(screen.getByText("What was my largest debit?"));
  expect(screen.getByDisplayValue("What was my largest debit?")).toBeTruthy();
});

it("keeps only two exchanges and shows formatted details after reopening", async () => {
  const post = vi.fn().mockImplementation(() => Promise.resolve(Response.json({
    answer:"You sent ₦30,000.00\nRecipient: Test Person\nBank: Example",status:"answered",retries:0
  })));
  vi.stubGlobal("fetch",post);
  render(<Chat id="one"/>);
  openChat();
  for (const q of ["First question","Second question","Last question"]) {
    type(q); ask(); await screen.findByText(q);
  }
  fireEvent.click(screen.getByLabelText("Close chat"));
  expect(screen.queryByRole("dialog")).toBeNull();
  openChat();
  expect(screen.queryByText("First question")).toBeNull();
  expect(screen.getAllByText("Test Person")).toHaveLength(2);
});
