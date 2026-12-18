// The judge's path on the live URL: no login, a decision with voice, the morning strip,
// and a real Step Functions escalation that waits for a human.
const { test, expect } = require("@playwright/test");

test("first screen says what it is and offers one action", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("A little sunlight");
  await expect(page.getByText("BP मशीन की फ़ोटो लें")).toBeVisible();
  await expect(page.getByRole("button", { name: /164\/96/ })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});

test("a high reading gives a Hindi decision, a voice, and the morning strip", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /164\/96/ }).click();
  await expect(page.locator("#card")).toHaveAttribute("data-level", /yellow|green/, { timeout: 30_000 });
  await expect(page.locator("#card-title")).not.toBeEmpty();
  expect(await page.locator("#audio").getAttribute("src")).toMatch(/^data:audio\/mpeg;base64,/);
  await expect(page.locator("#strip circle.dot")).toHaveCount(9);
  await expect(page.locator("#r-s")).toHaveText("164");
  await page.getByText("How AWS powers this").click();
  await expect(page.locator("#trail")).toContainText("Amazon Polly");
  await expect(page.locator("#rules")).toContainText("R1_SYMPTOMS");
});

test("a very high reading escalates through Step Functions until the family taps 'called'", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /186\/104/ }).click();
  await expect(page.locator("#card")).toHaveAttribute("data-level", "red", { timeout: 30_000 });
  await expect(page.locator("#escalate")).toBeVisible();
  await expect(page.locator("#pull")).toContainText("re-check", { timeout: 45_000 });   // never hidden below the fold
  const stillHigh = page.getByRole("button", { name: /184\/102/ });
  await expect(stillHigh).toBeVisible({ timeout: 45_000 });     // after the 20 s demo rest
  await stillHigh.click();
  const ack = page.getByRole("button", { name: "मैंने कॉल कर लिया" });
  await expect(ack).toBeVisible({ timeout: 30_000 });
  await ack.click();
  await expect(page.locator("#esc-done")).toContainText("Family tapped", { timeout: 30_000 });
});

test("wrong numbers can be corrected and re-checked", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /132\/84/ }).click();
  await expect(page.locator("#card")).toHaveAttribute("data-level", /green|yellow/, { timeout: 30_000 });
  await page.locator("#fix-btn").click();
  await expect(page.locator("#typed-form input[name=s]")).toHaveValue("132");
  await page.locator("#typed-form input[name=s]").fill("90");
  await page.locator("#typed-form input[name=d]").fill("120");
  await page.getByRole("button", { name: "देखिए" }).click();
  await expect(page.locator("#typed-err")).toBeVisible();      // upper must be above lower: caught before any API call
});

test("API rejects impossible numbers instead of guessing", async ({ request }) => {
  const r = await request.post("/api/try", { data: { typed: [80, 120, 70], city: "patna", sim_hour: 6 } });
  const body = await r.json();
  expect(body.ok).toBe(false);
});

test("the photo button is on the first screen, even on a small phone", async ({ page }) => {
  const w = page.viewportSize().width;
  await page.setViewportSize({ width: w, height: w < 600 ? 740 : 800 });
  await page.goto("/");
  const box = await page.locator("#upload-btn").boundingBox();
  expect(box.y + box.height).toBeLessThan(w < 600 ? 740 : 800);
});

test("bad requests get clear answers, and strangers are not counted as real elders", async ({ request }) => {
  const bad = await request.post("/api/try", { data: { typed: [124, 80, 72], sim_hour: 99 } });
  expect(bad.status()).toBe(400);
  expect((await request.get("/nope.png")).status()).toBe(404);
  expect((await request.head("/")).status()).toBe(200);
  expect(await (await request.get("/api/stats")).json()).toHaveProperty("visitors");
});

test("chest pain: a 112 call link, and the family alert names the symptom, not the BP", async ({ page }) => {
  await page.goto("/");
  await page.locator("#chest").check();
  await page.getByRole("button", { name: /132\/84/ }).click();
  await expect(page.locator("#card")).toHaveAttribute("data-level", "emergency", { timeout: 30_000 });
  await expect(page.locator("#next a")).toHaveAttribute("href", "tel:112");
  await expect(page.locator("#chest")).not.toBeChecked();
  const alert = page.locator("#phone-text");
  await expect(alert).toContainText("सीने में दर्द", { timeout: 30_000 });
  await expect(alert).toContainText("112");
  await expect(alert).not.toContainText("132/84");
  await page.locator("#pull-btn").click();                     // the bar leads to the alert
  await page.locator("#ack").click();
  await expect(page.locator("#esc-done")).toContainText("Family tapped", { timeout: 30_000 });
});
