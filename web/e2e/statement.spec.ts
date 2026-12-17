import path from "node:path";
import { test, expect } from "@playwright/test";

for (const width of [1280,390]) {
  test("upload, review, ask and switch at " + width, async ({page}) => {
    await page.setViewportSize({width,height:900});
    // Keep the production bundle unchanged and send only API traffic to the test process.
    await page.route("http://localhost:8000/**", route => route.continue({
      url: route.request().url().replace("http://localhost:8000", "http://127.0.0.1:8100"),
    }));
    await page.goto("/");
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({path:`test-results/landing-${width}.png`,fullPage:true});
    await page.getByRole("button",{name:"How it works"}).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await page.getByRole("button",{name:"Try a sample statement"}).click();
    await expect(page.locator("tbody tr")).toHaveCount(12);
    await page.screenshot({path:`test-results/ledger-${width}.png`,fullPage:true});
    const launch = page.getByRole("button",{name:"Ask your statement"});
    await launch.click();
    await expect(page.getByLabel("Statement question")).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(launch).toBeFocused();
    await page.locator(".legend button").filter({hasText:"transport"}).click();
    await expect(page.locator("tbody tr")).toHaveCount(3);
    await page.getByRole("button",{name:"Upload another statement"}).click();
    const question = "How much did I spend on transport in October 2025?";
    for (const [name, amount] of [["signed","₦3,000.00"],["split","₦2,500.00"]]) {
      await page.getByLabel("Choose CSV or PDF file").setInputFiles(
        path.resolve("../api/tests/fixtures",name + ".csv"));
      await page.getByRole("button",{name:"Analyse statement"}).click();
      await expect(page.locator("tbody tr")).toHaveCount(6);
      if (width === 390) {
        expect(await page.locator(".scroll").evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      }

      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      if (name === "signed") {
        await page.getByRole("button",{name:"Flagged only"}).click();
        await expect(page.locator("tbody tr")).toHaveCount(1);
        await expect(page.getByText(/possible duplicate/)).toBeVisible();
      }
      await launch.click();
      await expect(page.getByRole("log")).toBeEmpty();
      await page.getByLabel("Statement question").fill(question);
      await page.getByRole("button",{name:"Ask",exact:true}).click();
      await expect(page.getByRole("log")).toContainText("Transport: " + amount);
      await page.screenshot({path:`test-results/chat-${width}.png`});
      await page.getByLabel("Close chat").click();
      await page.getByRole("button",{name:"Upload another statement"}).click();
    }
    await page.getByLabel("Choose CSV or PDF file").setInputFiles(
      path.resolve("../api/tests/fixtures/locked.pdf"));
    await page.getByRole("button",{name:"Analyse statement"}).click();
    const password = page.getByLabel(/PDF password/);
    await password.fill("wrong");
    await page.getByRole("button",{name:"Unlock and analyse"}).click();
    await expect(page.locator("form").getByRole("alert")).toContainText("Incorrect PDF password");
    await expect(password).toHaveValue("");
    await password.fill("demo-only");
    await page.getByRole("button",{name:"Unlock and analyse"}).click();
    await expect(page.locator("tbody tr")).toHaveCount(3);
    await expect(page.getByText("₦261.00",{exact:true})).toBeVisible();
    await page.getByRole("button",{name:"Upload another statement"}).click();
    await expect(password).toHaveCount(0);
  });
}
