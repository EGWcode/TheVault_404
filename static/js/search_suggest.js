/*
    search_suggest.js

    The Pirate Cove Campus Marketplace
    CSC 405 Sp 26'
    Created by Nicco Hill 12/2/2026

Search suggestions for the header search bar (partials/cove_header.html).

How it works:
  1. The user types. We wait until they pause for 300 ms (DELAY_MS) so we
     don't ask the server on every single key.
  2. We ask GET /api/search/suggest?q=<text> for up to 5 listing titles.
  3. The titles show in a dropdown under the search bar, with the typed part in bold.
  4. Clicking one, or choosing it with the arrow keys and Enter, fills in the
     search bar and runs the search.
  5. The dropdown hides when the box is empty, on Escape, or when the user clicks away.

Running the search is left to the code that already does it:
  - on /storefronts, storefront.js filters the cards on every "input" event
  - on other pages, cove_header.js opens /storefronts?q=... when Enter is pressed
*/

const DELAY_MS = 300;

function attachSearchSuggest(input, options = {}) {
  const delay = options.delay ?? DELAY_MS;
  const fetchSuggestions = options.fetchSuggestions || requestSuggestions;

  // ---------- Build the dropdown ----------
  const list = document.createElement("ul");
  list.id = "searchSuggestions";
  list.className = "search-suggestions";
  list.setAttribute("role", "listbox");
  list.hidden = true;
  input.insertAdjacentElement("afterend", list);

  // Tell screen readers this box has a suggestion list
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-autocomplete", "list");
  input.setAttribute("aria-controls", list.id);
  input.setAttribute("aria-expanded", "false");
  input.setAttribute("autocomplete", "off"); // hide the browser's own history dropdown

  let suggestions = [];   // titles currently shown
  let highlighted = -1;   // which one the arrow keys are on (-1 = none)
  let timer = null;
  let filling = false;    // true while WE change the box, so it doesn't fetch again

  // ---------- Open, close, draw ----------
  function close() {
    clearTimeout(timer);
    suggestions = [];
    highlighted = -1;
    list.hidden = true;
    list.innerHTML = "";
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  function show(titles, typed) {
    suggestions = titles;
    highlighted = -1;
    list.innerHTML = "";
    if (!titles.length) return close();

    titles.forEach((title, index) => {
      const item = document.createElement("li");
      item.id = `searchSuggestion-${index}`;
      item.className = "search-suggestion";
      item.setAttribute("role", "option");
      item.setAttribute("aria-selected", "false");
      item.append(...boldMatch(title, typed));

      // mousedown would move focus off the search box and close the list before the click lands
      item.addEventListener("mousedown", (event) => event.preventDefault());
      item.addEventListener("click", () => {
        pick(title);
        // Run the search the same way pressing Enter does
        input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
      });
      list.appendChild(item);
    });

    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  function moveHighlight(step) {
    if (!suggestions.length) return;
    // wrap around: down from the last goes to the first, up from the first goes to the last
    highlighted = (highlighted + step + suggestions.length) % suggestions.length;

    list.querySelectorAll(".search-suggestion").forEach((item, index) => {
      const on = index === highlighted;
      item.classList.toggle("active", on);
      item.setAttribute("aria-selected", String(on));
    });
    input.setAttribute("aria-activedescendant", `searchSuggestion-${highlighted}`);
  }

  // Put the chosen title in the box. The "input" event lets storefront.js filter right away.
  function pick(title) {
    filling = true;
    input.value = title;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    filling = false;
    close();
  }

  // ---------- Typing ----------
  input.addEventListener("input", () => {
    if (filling) return;
    clearTimeout(timer);

    const typed = input.value.trim();
    if (!typed) return close();

    timer = setTimeout(async () => {
      try {
        const titles = await fetchSuggestions(typed);
        // Ignore an old answer if the user kept typing while we waited
        if (input.value.trim() === typed) show(titles, typed);
      } catch (error) {
        console.error("Could not load search suggestions:", error);
        close();
      }
    }, delay);
  });

  // ---------- Keys ----------
  // capture: true so this runs before cove_header.js's Enter handler,
  // which then searches for the title we just filled in.
  input.addEventListener("keydown", (event) => {
    if (list.hidden) return;

    if (event.key === "ArrowDown") {
      event.preventDefault(); // stop the cursor jumping to the end of the text
      moveHighlight(1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      moveHighlight(-1);
    } else if (event.key === "Enter") {
      if (highlighted >= 0) pick(suggestions[highlighted]);
      else close();
    } else if (event.key === "Escape") {
      close();
    }
  }, { capture: true });

  // ---------- Clicking away ----------
  document.addEventListener("click", (event) => {
    if (event.target !== input && !list.contains(event.target)) close();
  });

  return { close, list };
}

// Ask the server for up to 5 matching listing titles
async function requestSuggestions(typed) {
  const response = await fetch(`/api/search/suggest?q=${encodeURIComponent(typed)}`);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const data = await response.json();
  return Array.isArray(data.suggestions) ? data.suggestions : [];
}

// "Varsity Jacket" + "jack" -> ["Varsity ", <strong>Jack</strong>, "et"]
// Built from text nodes, never innerHTML, so a listing title can't inject HTML.
function boldMatch(title, typed) {
  const start = title.toLowerCase().indexOf(typed.toLowerCase());
  if (start === -1) return [document.createTextNode(title)];

  const strong = document.createElement("strong");
  strong.textContent = title.slice(start, start + typed.length);
  return [
    document.createTextNode(title.slice(0, start)),
    strong,
    document.createTextNode(title.slice(start + typed.length)),
  ];
}

// In the browser, switch it on for the header search bar.
// In tests (Jest), export the functions instead so each test sets up its own page.
if (typeof module !== "undefined") {
  module.exports = { attachSearchSuggest, boldMatch, DELAY_MS };
} else {
  const headerSearch = document.getElementById("searchInput");
  if (headerSearch) attachSearchSuggest(headerSearch);
}
