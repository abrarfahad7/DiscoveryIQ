import { test, expect } from "@playwright/test";

test("theme, named profile, watched history and custom collection persist", async ({
  page,
}) => {
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("Dark mode").click();
  await button("My library").click();
  await page.getByLabel("Profile name").fill("Taylor");
  await button("Create or open").click();
  await page.waitForURL(/profile=11/);
  await expect(button("Light mode")).toBeVisible();
  await button("View details").click();
  await button("Watched").click();
  await expect(button("Watched")).toHaveAttribute("aria-pressed", "true");
  await page.getByLabel("New collection").fill("Friday");
  await button("Add").click();
  await expect(button("Friday")).toHaveAttribute("aria-pressed", "true");
  await button("Close").click();
  await page.reload();
  await button("My library").click();
  await button("Friday").click();
  await expect(button("Details: Cinema 1")).toBeVisible();
  await expect(page.getByText(/1 watched/)).toBeVisible();
});
