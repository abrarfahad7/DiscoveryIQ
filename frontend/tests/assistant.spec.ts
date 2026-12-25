import { test, expect } from "@playwright/test";

test("Ask replaces the Explore grid, follows up, handles no results and resets", async ({
  page,
}) => {
  const items = [3, 2].map((id) => ({
    id,
    title: "Cinema " + id + " (1999)",
    genres: [id === 2 ? "Drama" : "Comedy"],
    score: 8,
  }));
  const prompts: string[] = [];
  await page.route("**/api/assistant", (route) => {
    prompts.push(route.request().postDataJSON().text);
    return route.fulfill({
      json: { reply: "Local matches", items: items.slice(prompts.length - 1) },
    });
  });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("Explore").click();
  await button("Natural language").click();
  const grid = page.locator("main article");
  await expect(grid).toHaveCount(24);
  await button("Next").click();
  await expect(grid).toHaveCount(6);
  const ask = async (text: string) => {
    await page.getByLabel("Ask DiscoverIQ").fill(text);
    await button("Ask").click();
  };
  await ask("adventures");
  await expect(grid).toHaveCount(2);
  await expect(grid.first()).toContainText("Cinema 3");
  await expect(button("Next")).toHaveCount(0);
  await page.getByLabel("Genre").selectOption("Drama");
  await expect(grid).toHaveCount(1);
  await expect(page.getByRole("button", { name: /Cinema 3 · 8/ })).toHaveCount(
    0,
  );
  await page.getByLabel("Genre").selectOption("");
  await ask("above 7");
  await expect(grid).toHaveCount(1);
  await expect(grid.first()).toContainText("Cinema 2");
  expect(prompts[1]).toBe("adventures\nabove 7");
  await ask("before 1900");
  await expect(
    page.getByText(/No matches. Try another description/),
  ).toBeVisible();
  await expect(grid).toHaveCount(0);
  await button("Reset").click();
  await expect(grid).toHaveCount(24);
  await expect(button("Next")).toBeVisible();
});
