/* 
storefront.js

  The Pirate Cove Campus Marketplace
  CSC 405 Sp 26
  Created by Day Ekoi - Iteration 4
  Date: 3/18/2026 - 3/22/2026
  Updated by Day Ekoi - Iteration 5 - 4/20/26 - fetchStorefronts now maps preview_image_1-4 to card carousel; falls back to banner_url if no previews set
  Updated by Day Ekoi - Iteration 5 - 4/20/26 - removed add-to-cart form from storefront cards (size, qty, add to bag); kept version history via comments

Description: This file is responsible for the behavior of the storefront homepage. As of now, it stores sample storefront data, creates storefront cards using that data, 
inserts the cards into the storefront grid in storefront.html, and handles the image carousel functionality for each storefront cards. 

This file works with:
- storefront.html
- storefront.css

This file will be updated to fetch real storefront data from the Flask API routes and display the actual storefronts created by users in the database.



STOREFRONT DATA

THESE ARE PLACEHOLDERS FOR NOW!!!!
it holds temp storefront data, creation of storefront cards, inserting them into the page, and handling image functionality 

Fields: 
    id: unique identifier for the storefront
    name: name of the storefront
    categories: array of categories/tags associated with the storefront
    items: number of items in the storefront
    logo: URL for the storefront's logo image
    images: array of URLs for the storefront's carousel images (4 images per storefront)


What needs to be replaced later: 
- The storefront data in the storefronts array to be fetched from the Flask API instead of being hardcoded, recieve JSON, render real storefronts
- Functionality & routing: menu button opens navigation pane, cart button routes to cart, account button routes to profile, Enter Storefront opens that store page
- Searching and page: search storefront name, 10 stores per page 
*/


let storefronts = [];




/* STROREFRONT CARDS 

Storefront cards/grid boxes will be generated dynamically from the storefronts array above. 
Each storefront will have a card with its logo, name, categories, item count, and about 4 images to appease to buyers.
 There are left and right arrows to navigate through the images.
*/

// Get the storefront grid container from the HTML where the cards will be inserted
const grid = document.getElementById("storefrontGrid");


// CREATE STOREFRONT CARD
// Rebuilt by Nicco Hill 12/2/2026: smaller, photo-first cards like Depop.
//  - The whole card is one link to the storefront (no separate Enter button).
//  - Square photo on top; small arrows and dots appear when there's more than one photo.
//  - Built with textContent, not innerHTML, so a store name can't inject HTML.
// ratings.js adds the star line into .storefront-card-body, same as before.

function createCard(store) {
  const images = Array.isArray(store.images) ? store.images.filter(Boolean) : [];
  const categories = Array.isArray(store.categories) ? store.categories : [];
  const items = store.items ?? 0;

  const card = document.createElement("a");
  card.className = "storefront-card";
  card.href = `/storefronts/${encodeURIComponent(store.id)}`;
  card.dataset.storefrontId = store.id; // Anthony Jackson 10/21/26: lets ratings.js find each card

  card.append(createCardPhoto(store.name, images));

  // Text under the photo: small logo + name, then item count and categories
  const body = el("div", "storefront-card-body");
  const header = el("div", "storefront-header");
  if (store.logo) {
    const logo = el("img", "storefront-logo");
    logo.src = store.logo;
    logo.alt = "";
    header.append(logo);
  } else {
    header.append(el("div", "storefront-logo storefront-logo-empty", store.name.charAt(0).toUpperCase()));
  }
  header.append(el("h2", "storefront-name", store.name));
  body.append(header);

  const itemLabel = `${items} ${items === 1 ? "item" : "items"}`;
  body.append(el("p", "storefront-meta", [itemLabel, ...categories].join(" · ")));

  card.append(body);
  return card;
}

// The square photo, with arrows + dots to flip through up to 4 photos
function createCardPhoto(storeName, images) {
  const shell = el("div", "carousel-shell");

  if (!images.length) {
    shell.append(el("div", "carousel-image carousel-empty", storeName.charAt(0).toUpperCase()));
    return shell;
  }

  const img = el("img", "carousel-image");
  img.src = images[0];
  img.alt = storeName;
  img.loading = "lazy";
  shell.append(img);
  if (images.length === 1) return shell;

  let index = 0;
  const dots = el("div", "carousel-dots");
  images.forEach(() => dots.append(el("span", "carousel-dot")));

  function show(newIndex) {
    index = (newIndex + images.length) % images.length; // wrap around at either end
    img.src = images[index];
    dots.querySelectorAll(".carousel-dot").forEach((dot, i) => dot.classList.toggle("active", i === index));
  }

  // The card is a link, so the arrows must stop the click from opening the storefront
  for (const [side, step, label] of [["left", -1, "Previous photo"], ["right", 1, "Next photo"]]) {
    const button = el("button", `carousel-btn ${side}`, side === "left" ? "\u2039" : "\u203A");
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      show(index + step);
    });
    shell.append(button);
  }

  shell.append(dots);
  show(0);
  return shell;
}

// Small helper: make an element with a class and (optional) text
function el(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}


// Close lightbox when clicking the overlay - Added by Day Ekoi 4/20/26
document.addEventListener("DOMContentLoaded", () => {
  const overlay = document.getElementById("lightboxOverlay");
  if (overlay) {
    overlay.addEventListener("click", () => {
      overlay.classList.remove("active");
    });
  }
});


/*  function to render all stores

this function loops through all storefrotn objects in the storefronts array, creates a card for each, and then inserts the cards into the storefront grid 
*/
// Updated by Ethan Williams 10/27/26: search, category filter and pagination
const STORES_PER_PAGE = 12; // 4 rows of the smaller cards on a laptop (was 6 big cards)
const browseState = {
  query: "",      // search box text
  category: "",   // selected chip ("" = All)
  page: 1,
};

function getVisibleStorefronts() {
  const query = browseState.query.toLowerCase();
  const category = browseState.category.toLowerCase();
  return storefronts.filter(store => {
    // a store matches if its name OR one of its listings matches (Nicco Hill 12/2/2026),
    // so picking a listing title from the search suggestions finds the store that sells it
    const matchesQuery = !query
      || store.name.toLowerCase().includes(query)
      || store.listingTitles.some(title => title.toLowerCase().includes(query));
    const matchesCategory = !category || store.categories.some(c => c.toLowerCase() === category);
    return matchesQuery && matchesCategory;
  });
}

function renderEmptyState() {
  const filtersOn = browseState.query || browseState.category;
  const box = document.createElement("div");
  box.className = "empty-state";

  const title = document.createElement("h2");
  const text = document.createElement("p");
  const action = document.createElement(filtersOn ? "button" : "a");
  action.className = "empty-state-btn";

  if (filtersOn) {
    // textContent, not innerHTML
    title.textContent = "No matches";
    const parts = [];
    if (browseState.query) parts.push(`"${browseState.query}"`);
    if (browseState.category) parts.push(browseState.category);
    text.textContent = `No storefronts match ${parts.join(" in ")} yet.`;
    action.type = "button";
    action.textContent = "Clear filters";
    action.addEventListener("click", clearFilters);
  } else {
    title.textContent = "No storefronts yet";
    text.textContent = "Be the first to open shop on campus.";
    action.href = "/storefronts/create";
    action.textContent = "Create Storefront";
  }

  box.append(title, text, action);
  grid.appendChild(box);
}

function renderPagination(totalPages) {
  const pagination = document.getElementById("pagination");
  if (!pagination) return;
  pagination.hidden = totalPages <= 1;
  document.getElementById("pageIndicator").textContent = `Page ${browseState.page} of ${totalPages}`;
  document.getElementById("prevPageBtn").disabled = browseState.page <= 1;
  document.getElementById("nextPageBtn").disabled = browseState.page >= totalPages;
}

function renderStorefronts() {
  if (!grid) return; // Updated by Day E 3/22/26
  grid.innerHTML = ""; // this clears the gird. Useful for if there needs to be re-rendering 

  const visible = getVisibleStorefronts();
  const totalPages = Math.max(1, Math.ceil(visible.length / STORES_PER_PAGE));
  browseState.page = Math.min(browseState.page, totalPages);

  if (!visible.length) {
    renderEmptyState();
  } else {
    const start = (browseState.page - 1) * STORES_PER_PAGE;
    visible.slice(start, start + STORES_PER_PAGE).forEach(store => { // loops through this page's stores
      const card = createCard(store); //creates a card for the current store object
      grid.appendChild(card); // inserts the created card into the storefront grid in the HTML
    });
  }

  renderPagination(totalPages);
}

function setCategory(category) {
  browseState.category = category;
  browseState.page = 1;
  document.querySelectorAll("#filterChips .chip[data-category]").forEach(chip => {
    const active = chip.dataset.category === category;
    chip.classList.toggle("active", active);
    chip.setAttribute("aria-pressed", String(active));
    // keep the selected chip in view
    if (active) chip.scrollIntoView({ block: "nearest", inline: "nearest" });
  });
  renderStorefronts();
}

function clearFilters() {
  browseState.query = "";
  if (searchInput) searchInput.value = "";
  setCategory("");
}


/* FETCH STOREFRONTS FROM FLASK API

This function requests storefront data from the Flask backend.
If the backend returns storefront data successfully, it replaces the placeholder storefronts array.
If the backend route is not ready yet or fails, the placeholder data will still be used.
*/
async function fetchStorefronts() {
  try {
    const response = await fetch("/api/storefronts");

    if (!response.ok) {
      throw new Error(`HTTP error! Status: ${response.status}`);
    }

    const data = await response.json();

    const storefrontArray = Array.isArray(data) ? data : [data]; // Updated by Day E 3/22/26

    storefronts = storefrontArray.map(store => { //updated 4/20/2026
      const previewImages = [
        store.preview_image_1,
        store.preview_image_2,
        store.preview_image_3,
        store.preview_image_4,
      ].filter(Boolean);

      return {
        id: store.id,
        name: store.brand_name || "Unnamed Storefront",
        categories: Array.isArray(store.categories)
          ? store.categories
          : String(store.categories || "")
              .split(",")
              .map(category => category.trim())
              .filter(Boolean),
        items: store.item_count || 0,
        listingTitles: Array.isArray(store.listing_titles) ? store.listing_titles : [],
        logo: store.logo_url || null,
        // Photos for the card: the seller's preview images, else their newest listings' photos,
        // else the banner (Nicco Hill 12/2/2026 - before, most cards showed an empty box)
        images: previewImages.length > 0 ? previewImages
          : (Array.isArray(store.listing_images) && store.listing_images.length > 0) ? store.listing_images
          : (store.banner_url ? [store.banner_url] : [])
      };
    });

    renderStorefronts();
  } catch (error) {
    console.error("Error fetching storefronts from Flask API:", error);
    if (grid) grid.innerHTML = `<p style="color:#888; font-style:italic; text-align:center; grid-column:1/-1; padding:2rem;">Could not load storefronts. Please try again.</p>`;
  }
}

// side menu is in cove_header.js

console.log(storefronts); // logs the storefronts array to the console for debugging purposes
console.log(grid); // logs the storefront grid element to the console for debugging purposes

// SEARCH BAR FUNCTIONALITY
// Added by Day E 4/9/26
// filters storefront cards in real time as the user types in the search bar

const searchInput = document.getElementById("searchInput");

// search
if (searchInput) {
    searchInput.addEventListener("input", () => {
        browseState.query = searchInput.value.trim();
        browseState.page = 1;
        renderStorefronts();
    });
}

// category chips
document.querySelectorAll("#filterChips .chip[data-category]").forEach(chip => {
    // click again to clear
    chip.addEventListener("click", () => {
        setCategory(browseState.category === chip.dataset.category ? "" : chip.dataset.category);
    });
});

// Previous / Next
const prevPageBtn = document.getElementById("prevPageBtn");
const nextPageBtn = document.getElementById("nextPageBtn");
if (prevPageBtn && nextPageBtn) {
    prevPageBtn.addEventListener("click", () => {
        browseState.page -= 1;
        renderStorefronts();
        window.scrollTo({ top: 0, behavior: "smooth" });
    });
    nextPageBtn.addEventListener("click", () => {
        browseState.page += 1;
        renderStorefronts();
        window.scrollTo({ top: 0, behavior: "smooth" });
    });
}

// apply ?q= and ?category= from the URL
const startParams = new URLSearchParams(window.location.search);
if (startParams.get("q") && searchInput) {
    searchInput.value = startParams.get("q");
    browseState.query = searchInput.value.trim();
}
if (startParams.get("category")) {
    setCategory(startParams.get("category"));
}

/* Initial render of the storefront cards. This will display the storefronts on the page when it is first loaded. */
fetchStorefronts(); // Updated by Day E 4/9/26 - this will now fetch real storefront data from the Flask API and then render the storefronts. If the API route is not ready or fails, it will fallback to rendering the placeholder storefronts. */

/* renderStorefronts(); // Updated by Day E 3/22/26 */

// unread badge is in cove_header.js
