import { test, expect } from "@playwright/test";
test("international filters, seasons and episode tracking", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const movie = {
    id: 1500000007,
    title: "Moon (2026)",
    kind: "tv",
    genres: ["Drama"],
  };
  await page.route("**/api/regions", (r) =>
    r.fulfill({ json: { language: ["ko"], country: ["KR"] } }),
  );
  await page.route("**/api/movies?*", (r) => {
    const params = new URL(r.request().url()).searchParams;
    const match =
      params.get("kind") === "tv" &&
      params.get("language") === "ko" &&
      params.get("genre") === "Drama";
    return r.fulfill({
      json: { items: match ? [movie] : [], total: match ? 1 : 0 },
    });
  });
  let watched = false;
  await page.route("**/api/users/10002/series/1500000007/1", (r) =>
    r.fulfill({ json: [{ number: 1, title: "Pilot", watched }] }),
  );
  await page.route("**/api/users/10002/series/1500000007/1/1", (r) => {
    watched = r.request().postDataJSON().watched;
    return r.fulfill({ json: watched });
  });
  await page.goto("/?profile=10002");
  await page.getByRole("button", { name: "Explore", exact: true }).click();
  await page.getByRole("button", { name: "K-drama", exact: true }).click();
  await page.getByLabel("Details: Moon").click();
  const check = page.getByRole("checkbox", { name: /Pilot/ });
  await check.click();
  await expect(check).toBeChecked();
  await page.keyboard.press("Escape");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
