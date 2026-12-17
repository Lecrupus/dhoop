// The judge's path on the live URL: no login, a decision with voice, the morning strip,
// and a real Step Functions escalation that waits for a human.
const { test, expect } = require("@playwright/test");

test("first screen says what it is and offers one action", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("धूप आने दीजिए");
  await expect(page.getByRole("link", { name: "Try it now" })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});

test("a high reading gives a Hindi decision, a voice, and the morning strip", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /164\/96/ }).click();
  await expect(page.locator("#card")).toHaveAttribute("data-level", /yellow|green/, { timeout: 30_000 });
  await expect(page.locator("#card-title")).not.toBeEmpty();
  expect(await page.locator("#audio").getAttribute("src")).toMatch(/^data:audio\/mpeg;base64,/);
  await expect(page.locator("#strip .hour")).toHaveCount(9);
  await page.getByText("How AWS powers this").click();
  await expect(page.locator("#trail")).toContainText("Amazon Polly");
  await expect(page.locator("#rules")).toContainText("R1_SYMPTOMS");
});

test("a very high reading escalates through Step Functions until the family taps 'called'", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /186\/104/ }).click();
  await expect(page.locator("#card")).toHaveAttribute("data-level", "red", { timeout: 30_000 });
  await expect(page.locator("#escalate")).toBeVisible();
  const stillHigh = page.getByRole("button", { name: /184\/102/ });
  await expect(stillHigh).toBeVisible({ timeout: 45_000 });     // after the 20 s demo rest
  await stillHigh.click();
  const ack = page.getByRole("button", { name: "✅ मैंने कॉल कर लिया" });
  await expect(ack).toBeVisible({ timeout: 30_000 });
  await ack.click();
  await expect(page.locator("#esc-done")).toContainText("Family confirmed", { timeout: 30_000 });
});

test("Hindi toggle switches the interface", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "हिंदी" }).click();
  await expect(page.getByRole("link", { name: "अभी आज़माइए" })).toBeVisible();
});

test("API rejects impossible numbers instead of guessing", async ({ request }) => {
  const r = await request.post("/api/try", { data: { typed: [80, 120, 70], city: "patna", sim_hour: 6 } });
  const body = await r.json();
  expect(body.ok).toBe(false);
});
