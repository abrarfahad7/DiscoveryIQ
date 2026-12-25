import { test, expect } from "@playwright/test";

test("format changes rerun the same prompt and the grid can show more than five results", async ({
  page,
}) => {
  const answers = [...Array(12)].map((_, i) => ({
    id: i + 1,
    title: "Cinema " + (i + 1) + " (1999)",
    genres: ["Drama"],
    kind: i % 2 ? "tv" : "movie",
    score: 7,
  }));
  const calls: { text: string; kind: string }[] = [];
  await page.route("**/api/assistant", (r) => {
    const body = r.request().postDataJSON();
    calls.push(body);
    return r.fulfill({
      json: {
        reply: "Local matches",
        related: ["space travel"],
        items: answers.filter((m) => !body.kind || m.kind === body.kind),
      },
    });
  });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("Explore").click();
  await button("Natural language").click();
  await page.getByLabel("Ask DiscoverIQ").fill("a lost spaceship");
  await button("Ask").click();
  const cards = page.locator("main article");
  await expect(cards).toHaveCount(12);
  await expect(page.getByText(/Related themes/)).toContainText("space travel");
  await button("TV series").click();
  await expect(cards).toHaveCount(6);
  await expect(cards.first()).toContainText("Cinema 2");
  await button("Movies").click();
  await expect(cards.first()).toContainText("Cinema 1");
  await expect(cards).toHaveCount(6);
  expect(calls.map((c) => c.kind)).toEqual(["", "tv", "movie"]);
  expect(calls.every((c) => c.text === "a lost spaceship")).toBeTruthy();
  await button("Reset").click();
  await expect(button("All titles")).toHaveAttribute("aria-pressed", "true");
});
