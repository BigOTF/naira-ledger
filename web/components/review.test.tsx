// @vitest-environment jsdom
import React from "react";
import {afterEach,expect,it,vi} from "vitest";
import {render,screen,fireEvent,cleanup} from "@testing-library/react";
import Review from "./review";
import {loadReview} from "../lib/statements";

afterEach(()=>{cleanup(); vi.unstubAllGlobals();});

const row={id:1,date:"2025-10-02",category:"transport",direction:"debit",description:"Taxi",amount_kobo:105,balance_kobo:null};

it("filters across pages and explains flags",async()=>{
  vi.stubGlobal("fetch",vi.fn()
    .mockResolvedValueOnce(Response.json({items:[row],total:2}))
    .mockResolvedValueOnce(Response.json({items:[{...row,id:2,description:"Lunch",category:"food"}],total:2}))
    .mockResolvedValueOnce(Response.json([{transaction_id:1,kind:"possible_duplicate",reason:"Matches another ride"}])));
  render(<Review id="a"/>);
  expect(await screen.findByText("Lunch")).toBeTruthy();
  fireEvent.click(screen.getByText("Flagged only"));
  expect(screen.queryByText("Lunch")).toBeNull();
  expect(screen.getByText(/Matches another ride/)).toBeTruthy();
  fireEvent.click(screen.getByText("Dismiss for this view"));
  expect(screen.queryByText(/Matches another ride/)).toBeNull();
  fireEvent.click(screen.getByText("Restore flags (1)"));
  expect(screen.getByText(/Matches another ride/)).toBeTruthy();
  fireEvent.keyDown(screen.getByLabelText("Category"),{key:"f"});
  expect(screen.getByText("No matching transactions.")).toBeTruthy();
});

it("preserves large kobo values",async()=>{
  vi.stubGlobal("fetch",vi.fn().mockResolvedValueOnce(new Response('{"total":1,"items":[{"amount_kobo":9007199254740993}]}')).mockResolvedValueOnce(Response.json([])));
  const result=await loadReview("id",new AbortController().signal);
  expect(result.rows[0].amount_kobo).toBe(BigInt("9007199254740993"));
});

it("discards the old statement and allows retry",async()=>{
  vi.stubGlobal("fetch",vi.fn()
    .mockResolvedValueOnce(Response.json({items:[row],total:1})).mockResolvedValueOnce(Response.json([]))
    .mockRejectedValueOnce(new Error())
    .mockResolvedValueOnce(Response.json({items:[],total:0})).mockResolvedValueOnce(Response.json([])));
  const view=render(<Review key="a" id="a"/>);
  expect(await screen.findByText("−₦1.05")).toBeTruthy();
  view.rerender(<Review key="b" id="b"/>);
  expect(screen.queryByText("Taxi")).toBeNull();
  fireEvent.click(await screen.findByText("Retry"));
  expect(await screen.findByText("No matching transactions.")).toBeTruthy();
});
