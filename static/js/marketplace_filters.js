/* Iteration 5 marketplace filter panel - Noah Green*/
(() => {
  const form = document.getElementById('marketplaceFilters');
  const storeGrid = document.getElementById('storefrontGrid');
  const results = document.getElementById('marketplaceFilterResults');
  if (!form || !results) return;

  const names = ['category', 'storefront', 'department', 'merch'];
  const fields = Object.fromEntries(names.map(name => [name, form.elements.namedItem(name)]));
  const status = document.getElementById('marketplaceFilterStatus');
  const grid = document.getElementById('marketplaceFilterGrid');
  const url = new URL(window.location.href);
  const pagination = storeGrid?.parentElement?.querySelector('.pagination');
  const endpoint = form.dataset.listingsEndpoint;

  function addOption(select, value, label = value) {
    value = String(value ?? '').trim();
    if (!value || Array.from(select.options).some(option => option.value.toLowerCase() === value.toLowerCase())) return;
    select.add(new Option(String(label), value));
  }

  function restoreSelections() {
    names.forEach(name => {
      const value = url.searchParams.get(name) || '';
      if (name === 'merch') {
        fields[name].checked = value === '1';
        return;
      }
      if (value) {
        const option = Array.from(fields[name].options).find(item => item.value.toLowerCase() === value.toLowerCase());
        if (option) fields[name].value = option.value;
        else if (name === 'storefront') {
          fields[name].add(new Option(value, value));
          fields[name].value = value;
        } else fields[name].value = '';
      } else fields[name].value = '';
    });
  }

  async function loadStorefrontOptions() {
    try {
      const response = await fetch('/api/storefronts');
      if (!response.ok) throw new Error('Storefronts unavailable');
      const data = await response.json();
      const stores = Array.isArray(data) ? data : data.storefronts;
      if (!Array.isArray(stores)) throw new Error('Invalid storefront response');
      stores.filter(store => store.is_active !== false).forEach(store => {
        const id = store.id ?? store.storefront_id;
        if (id != null) {
          const existing = Array.from(fields.storefront.options).find(option => option.value === String(id));
          if (existing) existing.textContent = store.brand_name || store.name || String(id);
          else addOption(fields.storefront, id, store.brand_name || store.name || id);
        }
      });
    } catch (_) {
      document.getElementById('marketplaceFilterOptionsStatus').textContent = 'Some filter options could not be loaded. Try refreshing the page.';
    }
  }

  function updateURL(clear = false) {
    const next = new URL(window.location.href);
    names.forEach(name => {
      const field = fields[name];
      const value = clear ? '' : (field.type === 'checkbox' ? (field.checked ? field.value : '') : field.value);
      if (value) next.searchParams.set(name, value);
      else next.searchParams.delete(name);
    });
    next.searchParams.delete('color');
    next.searchParams.delete('page');
    window.location.assign(next.href);
  }

  function listingCard(listing) {
    const card = document.createElement('article');
    card.className = 'marketplace-filter-card';
    const title = listing.title || listing.name || 'Untitled listing';
    const source = listing.image_url || listing.primary_image_url;
    if (typeof source === 'string' && /^(https?:\/\/|\/(?!\/))/i.test(source)) {
      const image = document.createElement('img');
      image.src = source;
      image.alt = title;
      image.loading = 'lazy';
      image.addEventListener('error', () => image.remove(), { once: true });
      card.append(image);
    }
    const heading = document.createElement('h3');
    heading.textContent = title;
    card.append(heading);
    const info = document.createElement('p');
    const price = listing.price == null ? NaN : Number(listing.price);
    info.textContent = [listing.brand_name || listing.storefront_name, Number.isFinite(price) ? '$' + price.toFixed(2) : '', listing.status === 'SOLD_OUT' ? 'Sold out' : ''].filter(Boolean).join(' · ');
    card.append(info);
    if (listing.storefront_id != null) {
      const link = document.createElement('a');
      link.href = '/storefronts/' + encodeURIComponent(String(listing.storefront_id));
      link.textContent = 'View Storefront';
      card.append(link);
    }
    return card;
  }

  async function loadFilteredListings() {
    const query = new URLSearchParams();
    names.forEach(name => {
      const field = fields[name];
      const value = field.type === 'checkbox' ? (field.checked ? field.value : '') : field.value;
      if (value) query.set(name, value);
    });
    if (!query.size) return;
    if (storeGrid) storeGrid.hidden = true;
    if (pagination) pagination.hidden = true;
    results.hidden = false;
    status.textContent = 'Loading matching listings…';
    try {
      const api = new URL(endpoint, window.location.origin);
      query.forEach((value, name) => api.searchParams.set(name, value));
      const response = await fetch(api.href);
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const data = await response.json();
      const listings = Array.isArray(data) ? data : data.listings;
      if (!Array.isArray(listings)) throw new Error('Invalid listing response');
      grid.replaceChildren(...listings.map(listingCard));
      status.textContent = listings.length ? `${listings.length} matching listing${listings.length === 1 ? '' : 's'}` : 'No listings match your filters. Try different options or Clear.';
    } catch (error) {
      console.error('Marketplace filtering:', error);
      status.textContent = 'Unable to load filtered listings. Please try again or clear the filters.';
    }
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    updateURL();
  });
  document.getElementById('marketplaceClearFilters').addEventListener('click', () => updateURL(true));
  restoreSelections();
  loadStorefrontOptions();
  loadFilteredListings();
})();
