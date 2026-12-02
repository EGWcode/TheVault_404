/**
 * @jest-environment jsdom
 */

// Search suggestion dropdown tests (static/js/search_suggest.js)
// Created by Nicco Hill 12/2/2026
// The server is faked with fetchSuggestions, and Jest's fake clock stands in for the
// 300 ms wait, so these tests run instantly and never touch the database.

const { attachSearchSuggest, boldMatch, DELAY_MS } = require("../static/js/search_suggest.js");

const TITLES = ["Jacket", "Jackson Tee", "Varsity Jacket"];

let input;
let fetchSuggestions;
let dropdown;

function type(text) {
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

function press(key) {
  const event = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true });
  input.dispatchEvent(event);
  return event;
}

// Let the 300 ms timer fire and the faked server answer
async function waitForSuggestions() {
  jest.advanceTimersByTime(DELAY_MS);
  await Promise.resolve();
  await Promise.resolve();
}

function shownTitles() {
  return [...dropdown.list.querySelectorAll(".search-suggestion")].map((li) => li.textContent);
}

beforeEach(() => {
  jest.useFakeTimers();
  document.body.innerHTML = `
    <div class="search-wrap"><input id="searchInput"></div>
    <p id="elsewhere">somewhere else on the page</p>
  `;
  input = document.getElementById("searchInput");
  fetchSuggestions = jest.fn().mockResolvedValue(TITLES);
  dropdown = attachSearchSuggest(input, { fetchSuggestions });
});

afterEach(() => {
  jest.useRealTimers();
});

describe("asking the server", () => {
  test("AC-01: waits until typing pauses, then asks once with the latest text", async () => {
    type("j");
    jest.advanceTimersByTime(100);
    type("ja");
    jest.advanceTimersByTime(100);
    type("jac");

    expect(fetchSuggestions).not.toHaveBeenCalled(); // still typing

    await waitForSuggestions();
    expect(fetchSuggestions).toHaveBeenCalledTimes(1);
    expect(fetchSuggestions).toHaveBeenCalledWith("jac");
  });

  test("AC-02: the real request goes to /api/search/suggest with the text encoded", async () => {
    document.body.innerHTML = '<div class="search-wrap"><input id="searchInput"></div>';
    input = document.getElementById("searchInput");
    global.fetch = jest.fn().mockResolvedValue({ ok: true, json: async () => ({ suggestions: ["Tee"] }) });
    dropdown = attachSearchSuggest(input); // no fake: uses fetch

    type("t & shirt");
    await waitForSuggestions();
    await Promise.resolve();

    expect(global.fetch).toHaveBeenCalledWith("/api/search/suggest?q=t%20%26%20shirt");
  });

  test("AC-03: an old answer is ignored if the user kept typing", async () => {
    type("jack");
    input.value = "jackets"; // changed while the request was out
    await waitForSuggestions();

    expect(dropdown.list.hidden).toBe(true);
  });

  test("AC-04: if the server fails, the dropdown just stays closed", async () => {
    fetchSuggestions.mockRejectedValue(new Error("offline"));
    jest.spyOn(console, "error").mockImplementation(() => {});

    type("jack");
    await waitForSuggestions();

    expect(dropdown.list.hidden).toBe(true);
  });
});

describe("showing the dropdown", () => {
  test("AC-05: shows the suggestions under the box with the typed part in bold", async () => {
    type("jack");
    await waitForSuggestions();

    expect(dropdown.list.hidden).toBe(false);
    expect(shownTitles()).toEqual(TITLES);
    expect(dropdown.list.querySelector("strong").textContent).toBe("Jack");
    expect(input.getAttribute("aria-expanded")).toBe("true");
  });

  test("AC-06: no matches means no dropdown", async () => {
    fetchSuggestions.mockResolvedValue([]);
    type("zzz");
    await waitForSuggestions();

    expect(dropdown.list.hidden).toBe(true);
  });

  test("AC-07: titles are shown as text, never as HTML", async () => {
    fetchSuggestions.mockResolvedValue(['<img src=x onerror="alert(1)">']);
    type("<img");
    await waitForSuggestions();

    expect(dropdown.list.querySelector("img")).toBeNull();
    expect(shownTitles()).toEqual(['<img src=x onerror="alert(1)">']);
  });
});

describe("hiding the dropdown", () => {
  test("AC-08: emptying the box hides it without asking the server", async () => {
    type("jack");
    await waitForSuggestions();
    type("");

    expect(dropdown.list.hidden).toBe(true);
    expect(fetchSuggestions).toHaveBeenCalledTimes(1);
  });

  test("AC-09: clicking somewhere else hides it", async () => {
    type("jack");
    await waitForSuggestions();
    document.getElementById("elsewhere").click();

    expect(dropdown.list.hidden).toBe(true);
  });

  test("AC-10: Escape hides it", async () => {
    type("jack");
    await waitForSuggestions();
    press("Escape");

    expect(dropdown.list.hidden).toBe(true);
  });
});

describe("choosing a suggestion", () => {
  test("AC-11: arrow keys move the highlight and wrap around", async () => {
    type("jack");
    await waitForSuggestions();

    expect(press("ArrowDown").defaultPrevented).toBe(true);
    expect(dropdown.list.querySelector(".active").textContent).toBe("Jacket");
    press("ArrowDown");
    press("ArrowDown");
    press("ArrowDown"); // past the last one, back to the first
    expect(dropdown.list.querySelector(".active").textContent).toBe("Jacket");
    press("ArrowUp"); // up from the first goes to the last
    expect(dropdown.list.querySelector(".active").textContent).toBe("Varsity Jacket");
    expect(input.getAttribute("aria-activedescendant")).toBe("searchSuggestion-2");
  });

  test("AC-12: Enter on a highlighted suggestion fills in the search", async () => {
    const searches = jest.fn();
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") searches(input.value); });

    type("jack");
    await waitForSuggestions();
    press("ArrowDown");
    press("ArrowDown");
    press("Enter");

    expect(input.value).toBe("Jackson Tee");
    expect(dropdown.list.hidden).toBe(true);
    // cove_header.js's Enter handler runs after ours and sees the filled-in title
    expect(searches).toHaveBeenCalledWith("Jackson Tee");
  });

  test("AC-13: clicking a suggestion fills in the search and runs it", async () => {
    const searches = jest.fn();
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") searches(input.value); });

    type("jack");
    await waitForSuggestions();
    dropdown.list.querySelectorAll(".search-suggestion")[2].click();

    expect(input.value).toBe("Varsity Jacket");
    expect(dropdown.list.hidden).toBe(true);
    expect(searches).toHaveBeenCalledWith("Varsity Jacket");
  });

  test("AC-14: filling in the box tells storefront.js to filter, without asking for suggestions again", async () => {
    const filters = jest.fn();
    input.addEventListener("input", () => filters(input.value));

    type("jack");
    await waitForSuggestions();
    dropdown.list.querySelector(".search-suggestion").click();
    await waitForSuggestions();

    expect(filters).toHaveBeenLastCalledWith("Jacket");
    expect(fetchSuggestions).toHaveBeenCalledTimes(1);
    expect(dropdown.list.hidden).toBe(true);
  });

  test("AC-15: Enter with nothing highlighted searches what was typed", async () => {
    type("jack");
    await waitForSuggestions();
    press("Enter");

    expect(input.value).toBe("jack");
    expect(dropdown.list.hidden).toBe(true);
  });
});

describe("boldMatch", () => {
  test("AC-16: bolds the matching part wherever it is, ignoring capitals", () => {
    const parts = boldMatch("Varsity Jacket", "JACK");
    expect(parts.map((p) => p.textContent)).toEqual(["Varsity ", "Jack", "et"]);
    expect(parts[1].tagName).toBe("STRONG");
  });

  test("AC-17: no match returns the plain title", () => {
    expect(boldMatch("Hoodie", "jack").map((p) => p.textContent)).toEqual(["Hoodie"]);
  });
});
