import { test, expect } from "@playwright/test";

test("mobile search, genre filter and pagination", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: "Explore", exact: true }).click();
  await page.getByRole("button", { name: "Next", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Details: Cinema 25", exact: true }),
  ).toBeVisible();
  await page.getByRole("searchbox").fill("Cinema 2");
  await page.getByLabel("Genre").selectOption("Drama");
  await expect(page.locator("main article")).toHaveCount(1);
  await page.getByLabel("Details: Cinema 2", { exact: true }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.keyboard.press("Escape");
  await page.getByRole("searchbox").fill("unavailable");
  await expect(page.getByText(/No matches/)).toBeVisible();
});

test("feedback persists, reranks, hides and restores", async ({ page }) => {
  await page.goto("/");
  const dialog = page.getByRole("dialog");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await expect(page.locator("h1")).toHaveText("Cinema 1");
  await button("Save: Cinema 1").click();
  await expect(button("Remove from saved: Cinema 1")).toBeVisible();
  await button("View details").click();
  await expect(
    dialog.getByLabel("Details: Cinema 3", { exact: true }),
  ).toBeVisible();
  await button("Like").click();
  await expect(button("Liked")).toBeVisible();
  await button("Rate 5").click();
  await expect(button("Rate 5")).toHaveAttribute("aria-pressed", "true");
  await button("Close").click();
  await expect(page.locator("h1")).toHaveText("Cinema 3");
  await button("View details").click();
  await button("Hide").click();
  await expect(page.locator("h1")).toHaveText("Cinema 2");
  await page.reload();
  await button("My library").click();
  await expect(button("Details: Cinema 1")).toBeVisible();
  await page.locator("summary").click();
  await expect(page.locator(".experiment")).toContainText("hybrid");
  await button("Rated").click();
  await button("Details: Cinema 1").click();
  await expect(button("Rate 5")).toHaveAttribute("aria-pressed", "true");
  await expect(
    dialog.getByRole("button", { name: "Liked", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await button("Close").click();
  await button("Hidden").click();
  await button("Details: Cinema 3").click();
  await button("Restore").click();
  await expect(page.getByText("Restored", { exact: true })).toBeVisible();
  await button("Close").click();
  await button("Discover").click();
  await expect(page.locator("h1")).toHaveText("Cinema 3");
});
