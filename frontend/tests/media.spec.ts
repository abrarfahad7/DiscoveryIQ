import { test, expect } from "@playwright/test";

test("posters, distinct scores, cast and safe trailer links", async ({
  page,
}) => {
  await page.route("**/api/tmdb/enabled", (route) =>
    route.fulfill({ json: true }),
  );
  await page.route("https://upload.wikimedia.org/**", (route) => route.abort());
  await page.route("**/api/movies/*/media*", (route) =>
    route.fulfill({
      json: {
        average: 4.5,
        votes: 8,
        unavailable: false,
        tmdb: {
          tmdbId: 123,
          poster: "/fixture.jpg",
          backdrop: "/fixture.jpg",
          rating: 7.8,
          votes: 20,
          overview: "A synthetic film about the ocean.",
          runtime: 92,
          cast: [{ name: "Test Actor", character: "Captain" }],
          trailer: "https://www.youtube.com/watch?v=abcdefghijk",
        },
      },
    }),
  );
  await page.route("**/fixture.jpg", (route) =>
    route.fulfill({
      contentType: "image/svg+xml",
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="2" height="3"><rect width="2" height="3" fill="teal"/></svg>',
    }),
  );
  await page.goto("/");
  await expect(page.locator(".hero img.art")).toBeVisible();
  await expect(page.locator("main article img.art").first()).toBeVisible();
  await page.getByText("View details", { exact: true }).click();
  const modal = page.getByRole("dialog");
  await expect(modal).toContainText("A synthetic film about the ocean.");
  await expect(modal).toContainText("7.8/10");
  await expect(modal).toContainText("4.5/5");
  await expect(modal).toContainText("Test Actor");
  await expect(modal).toContainText("Captain");
  await expect(modal.getByText("Watch trailer")).toHaveAttribute(
    "href",
    "https://www.youtube.com/watch?v=abcdefghijk",
  );
});
