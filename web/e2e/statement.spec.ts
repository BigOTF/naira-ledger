import path from "node:path";
import { test, expect } from "@playwright/test";

test("account history survives logout and honours deletion",async({page})=>{
  await page.route("http://localhost:8000/**",route=>route.continue({
    url:route.request().url().replace("http://localhost:8000","http://localhost:8100"),
  }));
  await page.goto("/");
  const history=page.getByRole("button",{name:"History",exact:true});
  const dialog=page.getByRole("dialog");
  async function login(first:boolean){
    await page.getByRole("button",{name:first?"Sign up":"Sign in",exact:true}).click();
    await dialog.getByLabel("Username").fill("demo_user");
    await dialog.getByLabel("Password").fill("synthetic-password");
    await dialog.getByRole("button",{name:first?"Register":"Sign in"}).click();
    await expect(dialog.getByText("Signed in as demo_user")).toBeVisible();
    if(first) await expect(dialog.locator("code")).toHaveText(/^[a-f0-9]{32}$/);
    expect(await page.evaluate(()=>document.cookie.includes("ledger="))).toBe(false);
    expect(await page.evaluate(()=>sessionStorage.getItem("ledger-token"))).toBeNull();
  }
  await login(true);
  await page.keyboard.press("Escape");
  await page.getByText("Try a sample statement").click();
  await expect(page.locator("tbody tr")).toHaveCount(12);
  await page.reload();
  await page.getByRole("button",{name:"Sign out"}).click();
  await expect(page.locator("tbody tr")).toHaveCount(0);
  await login(false);
  await dialog.getByText(/12 transactions/).click();
  await expect(page.locator("tbody tr")).toHaveCount(12);
  const category=page.getByLabel("Edit category for transaction 2",{exact:true});
  await expect(category).toHaveCount(0);
  await page.getByText("Edit categories",{exact:true}).click();
  await category.press("Enter");
  await page.getByRole("option",{name:"rent",exact:true}).click();
  await expect(category).toContainText("rent");
  await expect(page.locator(".scroll-meter")).toBeVisible();
  await expect(page.locator(".legend")).toContainText("rent");
  await page.getByText("Finish editing",{exact:true}).click();
  await expect(category).toHaveCount(0);
  await expect(page.locator("tbody tr").nth(1).locator(".tag").first()).toHaveText("rent");
  await page.getByText("Privacy & deletion").click();
  page.once("dialog",d=>d.accept());
  await page.getByText("Delete now").click();
  await expect(page.locator("tbody tr")).toHaveCount(0);
  await history.click();
  await expect(dialog).toContainText("No statements here yet.");
});

test("guide tracks keyboard scrolling and respects reduced motion",async({page})=>{
  await page.setViewportSize({width:390,height:540});
  await page.emulateMedia({reducedMotion:"no-preference"});
  await page.goto("/");
  const open=page.getByRole("button",{name:"How it works"});
  await open.click();
  const body=page.getByRole("region",{name:"Statement guide"});
  const progress=page.locator(".guide-progress");
  const width=()=>progress.evaluate(el=>el.getBoundingClientRect().width);
  await expect.poll(width).toBe(0);
  await body.focus();
  await page.keyboard.press("End");
  await expect.poll(width).toBeGreaterThan(300);
  await expect(page.getByRole("button",{name:"Close guide"})).toBeInViewport();
  await page.keyboard.press("Escape");
  await open.click();
  await expect.poll(width).toBe(0);
  await page.emulateMedia({reducedMotion:"reduce"});
  await page.reload();
  await open.click();
  await expect(progress).toHaveCount(0);
  await body.focus();
  await page.keyboard.press("End");
  await expect.poll(()=>body.evaluate(el=>el.scrollTop)).toBeGreaterThan(0);
});

for (const width of [1280,390]) {
  test("upload, review, ask and switch at " + width, async ({page}) => {
    await page.setViewportSize({width,height:900});
    // Keep the production bundle unchanged and send only API traffic to the test process.
    await page.route("http://localhost:8000/**", route => route.continue({
      url: route.request().url().replace("http://localhost:8000", "http://localhost:8100"),
    }));
    await page.goto("/");
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({path:`test-results/landing-${width}.png`,fullPage:true});
    await page.getByRole("button",{name:"How it works"}).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(page.getByRole("dialog")).toContainText("Sign in to save and compare");
    await expect(page.getByRole("dialog")).toContainText("Signing in won’t move guest uploads");
    const guide=page.getByRole("dialog",{name:"How it works"});
    await guide.click({position:{x:12,y:40}});
    await expect(guide).toBeVisible();
    await page.mouse.click(4,450);
    await expect(guide).toBeHidden();
    const help=page.getByRole("button",{name:"How it works"});
    await expect(help).toBeFocused();
    await help.click();
    await page.getByRole("button",{name:"Close guide"}).click();
    await expect(guide).toBeHidden();
    await page.getByRole("button",{name:"Try a sample statement"}).click();
    await expect(page.locator("tbody tr")).toHaveCount(12);
    await expect(page.getByRole("button",{name:"Sign up",exact:true})).toBeVisible();
    expect(await page.locator(".trend>div").first().evaluate(el=>el.scrollWidth<=el.clientWidth)).toBe(true);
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
