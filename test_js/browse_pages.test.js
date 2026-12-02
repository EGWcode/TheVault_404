/**
 * @jest-environment jsdom
 */

// Browse page tests for Noah Green's screens (static/js/discover.js):
// Brands, Categories, New Drops and Hot!
// Created by Nicco Hill 12/2/2026. Adds to Noah's own tests in discover.test.js.
// The server is faked with a mock fetch, so no database is needed.

const STORES = [
  { id: 2, brand_name: "Zeta Threads", item_count: 1, categories: "Vintage, Menswear", is_active: true },
  { id: 1, brand_name: "Alpha Wear", item_count: 3, categories: '["Womenswear"]', is_active: true },
  { id: 3, brand_name: "Closed Shop", item_count: 0, categories: "", is_active: false },
];

const PRODUCTS = [
  { id: 10, storefront_id: 1, title: "Denim Jacket", price: 45, status: "ACTIVE", brand_name: "Alpha Wear", image_url: "/static/uploads/a.png", units_ordered: 1 },
  { id: 11, storefront_id: 2, title: "Retro Tee", price: 12.5, status: "SOLD_OUT", brand_name: "Zeta Threads", image_url: "javascript:alert(1)", units_ordered: 7 },
];

// Build Noah's page for one browse screen, fake the server, and load discover.js
async function openPage(page, apiAnswer, { url = "/", ok = true } = {}) {
  window.history.replaceState(null, "", url);
  document.body.dataset.page = page;
  document.body.innerHTML = `
    <input id="browseSearch">
    <div id="categoryFilters"></div>
    <h2 id="resultsHeading"></h2>
    <div id="results"></div>
  `;
  global.fetch = jest.fn().mockResolvedValue({ ok, status: ok ? 200 : 500, json: async () => apiAnswer });
  jest.resetModules();
  require("../static/js/discover.js");
  // let the fake fetch answer and the cards draw
  for (let i = 0; i < 5; i++) await Promise.resolve();
}

const cardTitles = () => [...document.querySelectorAll(".card-title")].map((el) => el.textContent);
const stateText = () => document.querySelector(".state-message")?.textContent || "";

function search(text) {
  const box = document.getElementById("browseSearch");
  box.value = text;
  box.dispatchEvent(new Event("input"));
}

beforeEach(() => {
  jest.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(() => {
  jest.restoreAllMocks();
});

describe("Brands page", () => {
  test("BP-01: shows open storefronts A to Z, and leaves out closed ones", async () => {
    await openPage("brands", STORES);

    expect(global.fetch).toHaveBeenCalledWith("/api/storefronts");
    expect(cardTitles()).toEqual(["Alpha Wear", "Zeta Threads"]);
  });

  test("BP-02: each card links to its storefront and says how many listings it has", async () => {
    await openPage("brands", STORES);

    const cards = document.querySelectorAll(".item-card");
    expect(cards[0].getAttribute("href")).toBe("/storefronts/1");
    expect(cards[0].querySelector(".card-meta").textContent).toBe("3 listings · Womenswear");
    expect(cards[1].querySelector(".card-meta").textContent).toBe("1 listing · Vintage · Menswear");
  });

  test("BP-03: the search box filters by brand name or category, ignoring capitals", async () => {
    await openPage("brands", STORES);

    search("ZETA");
    expect(cardTitles()).toEqual(["Zeta Threads"]);
    search("womens");
    expect(cardTitles()).toEqual(["Alpha Wear"]);
    search("");
    expect(cardTitles()).toEqual(["Alpha Wear", "Zeta Threads"]);
  });

  test("BP-04: a search with no matches shows the empty message", async () => {
    await openPage("brands", STORES);
    search("nothing like this");

    expect(cardTitles()).toEqual([]);
    expect(stateText()).toContain("No storefronts found");
  });

  test("BP-05: no storefronts at all shows a friendly empty message", async () => {
    await openPage("brands", []);
    expect(stateText()).toContain("No storefronts are available right now");
  });

  test("BP-06: a server error shows the error message", async () => {
    await openPage("brands", {}, { ok: false });
    expect(document.querySelector(".state-error")).not.toBeNull();
    expect(stateText()).toContain("Unable to load storefronts");
  });
});

describe("Categories page", () => {
  test("BP-07: shows a chip per category with counts, plus All", async () => {
    await openPage("categories", STORES);

    const chips = [...document.querySelectorAll(".category-chip")].map((c) => c.textContent);
    expect(chips).toEqual(["All (2)", "Menswear (1)", "Vintage (1)", "Womenswear (1)"]);
    expect(document.getElementById("resultsHeading").textContent).toBe("All Storefronts");
  });

  test("BP-08: clicking a chip filters the stores, marks the chip, and updates the URL", async () => {
    await openPage("categories", STORES);

    [...document.querySelectorAll(".category-chip")].find((c) => c.textContent.startsWith("Vintage")).click();

    expect(cardTitles()).toEqual(["Zeta Threads"]);
    expect(document.getElementById("resultsHeading").textContent).toBe("Vintage Storefronts");
    const pressed = document.querySelector('.category-chip[aria-pressed="true"]');
    expect(pressed.textContent).toBe("Vintage (1)");
    expect(window.location.search).toBe("?category=Vintage");
  });

  test("BP-09: opening /categories?category=Womenswear starts with that category picked", async () => {
    await openPage("categories", STORES, { url: "/categories?category=Womenswear" });

    expect(cardTitles()).toEqual(["Alpha Wear"]);
    expect(document.querySelector('.category-chip[aria-pressed="true"]').textContent).toBe("Womenswear (1)");
  });
});

describe("New Drops page", () => {
  test("BP-10: asks for the newest listings and shows them with prices", async () => {
    await openPage("new", PRODUCTS);

    expect(global.fetch).toHaveBeenCalledWith("/api/discover/listings?sort=new&limit=48");
    expect(cardTitles()).toEqual(["Denim Jacket", "Retro Tee"]);
    const prices = [...document.querySelectorAll(".card-price")].map((p) => p.textContent);
    expect(prices).toEqual(["$45.00", "$12.50"]);
  });

  test("BP-11: says whether each item is available or sold out", async () => {
    await openPage("new", PRODUCTS);

    const metas = [...document.querySelectorAll(".card-meta")].map((m) => m.textContent);
    expect(metas).toEqual(["Alpha Wear · Available", "Zeta Threads · Sold out"]);
  });

  test("BP-12: no listings shows the New Drops empty message", async () => {
    await openPage("new", []);
    expect(stateText()).toContain("No new drops yet");
  });
});

describe("Hot! page", () => {
  test("BP-13: shows how many units of each item were ordered", async () => {
    await openPage("hot", PRODUCTS);

    expect(global.fetch).toHaveBeenCalledWith("/api/discover/listings?sort=hot&limit=48");
    const metas = [...document.querySelectorAll(".card-meta")].map((m) => m.textContent);
    expect(metas).toEqual(["Alpha Wear · 1 unit ordered", "Zeta Threads · 7 units ordered"]);
  });

  test("BP-14: no orders yet shows the Hot! empty message", async () => {
    await openPage("hot", []);
    expect(stateText()).toContain("No popular listings yet");
  });
});

describe("Safety", () => {
  test("BP-15: only safe image addresses are used; anything else gets the placeholder", async () => {
    await openPage("new", PRODUCTS);

    const media = document.querySelectorAll(".card-media");
    expect(media[0].tagName).toBe("IMG");
    expect(media[0].getAttribute("src")).toBe("/static/uploads/a.png");
    expect(media[1].tagName).toBe("DIV"); // javascript: URL refused
    expect(media[1].textContent).toBe("THE PIRATE COVE");
  });

  test("BP-16: titles and brand names are shown as text, never as HTML", async () => {
    await openPage("brands", [{ id: 9, brand_name: '<img src=x onerror="alert(1)">', is_active: true }]);

    expect(document.querySelector("#results img")).toBeNull();
    expect(cardTitles()).toEqual(['<img src=x onerror="alert(1)">']);
  });
});
