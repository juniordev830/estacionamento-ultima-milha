"use strict";

const byId = id => document.getElementById(id);
const text = id => byId(id).value.trim();
const pageSize = 12;
let selectedCity = null, selectedPlace = null, selectedProduct = null;
let detailRequest = null, cityRequest = null, categoryOffset = 0;
const pages = {};
const loadedCategories = new Map();

function status(id, message, error = false) {
  const node = byId(id);
  node.textContent = message;
  node.classList.toggle("error", error);
}

function node(tag, value, className) {
  const result = document.createElement(tag);
  if (value !== undefined) result.textContent = String(value);
  if (className) result.className = className;
  return result;
}

function information(container, rows) {
  const dl = node("dl");
  for (const [label, value] of rows) {
    dl.append(node("dt", label), node("dd", value ?? "Não informado"));
  }
  container.append(dl);
}

function sourceFields(source) {
  return [["Fonte", source.name], ["Tipo de fonte", source.source_type],
    ["Atribuição", source.attribution], ["Licença", source.license_url],
    ["Termos da fonte", source.terms_url]];
}

function card(title, subtitle, label, select, accessibleContext = "") {
  const result = node("article", undefined, "card");
  const button = node("button", label);
  button.type = "button";
  button.setAttribute("aria-label", label + ": " + title + (accessibleContext ? " · " + accessibleContext : ""));
  button.addEventListener("click", select);
  result.append(node("h3", title), node("p", subtitle), button);
  return result;
}

class CatalogError extends Error {}
async function api(path, params = {}, signal) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== "" && value !== null && value !== undefined) query.set(key, value);
  }
  const url = "/api/v1/" + path + (query.size ? "?" + query.toString() : "");
  const response = await fetch(url, {signal, cache:"no-store", redirect:"error",
    headers:{Accept:"application/json"}});
  if (!response.ok) {
    throw new CatalogError(response.status === 503 ? "Catálogo indisponível. Confira o banco local."
      : response.status === 422 ? "Filtros inválidos. Confira os campos."
      : response.status === 404 ? "Registro não encontrado no catálogo." : "Consulta indisponível.");
  }
  return response.json();
}
function publicError(error) {
  return error instanceof CatalogError ? error.message : "Não foi possível consultar o catálogo local.";
}

function pager(name, render) {
  const controls = byId(name + "-pages");
  const [previous, next] = controls.querySelectorAll("button");
  const retry = node("button", "Tentar novamente");
  retry.type = "button";
  retry.hidden = true;
  controls.append(retry);
  let path = null, params = {}, offset = 0, request = null;
  function buttons(loaded, count = 0, failed = false) {
    retry.hidden = !failed;
    retry.disabled = !failed;
    previous.disabled = !loaded || offset === 0;
    next.disabled = !loaded || count < pageSize || offset + pageSize > 100000;
    controls.querySelector("span").textContent = path ? "Página " + (Math.floor(offset / pageSize) + 1) : "";
  }
  function reset(message = "") {
    request?.abort();
    request = null;
    path = null;
    offset = 0;
    buttons(false);
    byId(name + "-list").replaceChildren();
    status(name + "-status", message);
  }
  async function load() {
    if (!path) return;
    request?.abort();
    const operation = new AbortController();
    request = operation;
    buttons(false);
    byId(name + "-list").replaceChildren();
    status(name + "-status", "Consultando catálogo…");
    try {
      const rows = await api(path, {...params, limit:pageSize, offset}, operation.signal);
      if (operation !== request) return;
      if (!Array.isArray(rows)) throw new CatalogError("Resposta inesperada do catálogo.");
      byId(name + "-list").replaceChildren(...rows.map(render));
      status(name + "-status", rows.length ? rows.length + " resultado(s) nesta página."
        : "Nenhum resultado nesta página do catálogo.");
      buttons(true, rows.length);
    } catch (error) {
      if (operation !== request) return;
      status(name + "-status", publicError(error), true);
      buttons(true, 0, true);
    }
  }
  // Move focus before disabling the activated control. The result status is
  // just before the cards, so Tab can reach the new results in reading order.
  const resultStatus = byId(name + "-status");
  resultStatus.tabIndex = -1;
  function navigate(event, delta) {
    if (document.activeElement === event.currentTarget) resultStatus.focus();
    offset += delta;
    load();
  }
  retry.addEventListener("click", event => navigate(event, 0));
  previous.addEventListener("click", event => navigate(event, -pageSize));
  next.addEventListener("click", event => navigate(event, pageSize));
  buttons(false);
  return {reset, search(nextPath, nextParams) {
    path = nextPath;
    params = {...nextParams};
    offset = 0;
    return load();
  }};
}

function masterMode() {
  return byId("product-mode").value === "master";
}
function validMasterCurrency() {
  return /^[A-Z]{3}$/.test(text("master-currency"));
}
function updatePriceActions() {
  byId("compare-button").disabled = !(selectedCity && selectedProduct &&
    (!masterMode() || validMasterCurrency()));
  byId("history-button").disabled = masterMode() || !(selectedCity && selectedProduct && selectedPlace);
}
function configureProductMode() {
  const master = masterMode();
  byId("product-mode").disabled = !selectedCity;
  byId("product-query-label").hidden = master;
  byId("product-query").disabled = !selectedCity || master;
  byId("master-currency-label").hidden = !master;
  byId("master-currency").disabled = !selectedCity || !master;
  byId("product-search").disabled = !selectedCity;
  byId("product-search").textContent = master ? "Listar produtos mestres" : "Buscar produtos";
  byId("history-button").hidden = master;
  byId("history-panel").hidden = master;
  status("product-mode-note", master
    ? "Modo mestre: definição, variante e unidade revisadas; somente vínculos aprovados por fonte e vigência. O catálogo de definições é geral; compare no município e na moeda escolhidos. Histórico disponível apenas no modo legado."
    : "Modo legado: mesma chave observada, moeda e unidade; a chave não comprova equivalência entre fontes.");
  updatePriceActions();
}

function clearPlace() {
  detailRequest?.abort();
  detailRequest = null;
  selectedPlace = null;
  byId("place-detail").replaceChildren();
  status("detail-status", "Escolha um lugar dos resultados.");
  pages.history.reset();
  updatePriceActions();
}
function clearProduct() {
  selectedProduct = null;
  byId("selected-product").textContent = masterMode()
    ? "Selecione uma definição mestre revisada."
    : "Selecione uma combinação de chave, moeda e unidade.";
  pages.compare.reset();
  pages.history.reset();
  updatePriceActions();
}

function cityIdentity(city) {
  return city.state_code + " · " + (city.ibge_code ? "IBGE " + city.ibge_code : "IBGE não informado · ID " + city.id);
}
function cityFields(city) {
  return city.name + " / " + cityIdentity(city);
}
async function selectCity(city) {
  cityRequest?.abort();
  const operation = new AbortController();
  cityRequest = operation;
  selectedCity = city;
  clearPlace();
  clearProduct();
  byId("selected-city").textContent = cityFields(city);
  byId("place-fields").disabled = false;

  byId("place-form").reset();
  byId("product-form").reset();
  configureProductMode();
  searchPlaces();
  searchProducts();
  try {
    const detail = await api("cities/" + encodeURIComponent(city.id), {}, operation.signal);
    if (operation !== cityRequest) return;
    byId("selected-city").textContent = cityFields(detail);
    try {
      const origin = await api("cities/" + encodeURIComponent(city.id) + "/provenance", {}, operation.signal);
      if (operation !== cityRequest) return;
      byId("selected-city").textContent += origin.source_url
        ? " · Fonte municipal: IBGE Localidades · Coletado em " + origin.retrieved_at
        : " · Proveniência municipal não registrada";
    } catch (error) {
      if (operation === cityRequest) byId("selected-city").textContent += " · Proveniência indisponível";
    }
  } catch (error) {
    if (operation === cityRequest) byId("selected-city").textContent = cityFields(city) + " · detalhe indisponível";
  }
}

async function selectPlace(place) {
  clearPlace();
  const operation = new AbortController();
  detailRequest = operation;
  status("detail-status", "Consultando detalhes…");
  try {
    const detail = await api("places/" + encodeURIComponent(place.id), {}, operation.signal);
    if (operation !== detailRequest) return;
    if (!selectedCity || detail.city_id !== selectedCity.id) throw new CatalogError("O lugar não pertence ao município selecionado.");
    selectedPlace = detail;
    status("detail-status", detail.name);
    information(byId("place-detail"), [["Endereço público", detail.address],
      ["Latitude do lugar", detail.latitude], ["Longitude do lugar", detail.longitude],
      ["Última verificação", detail.last_verified_at], ["Atualizado em", detail.updated_at],
      ...sourceFields(detail.source)]);
    updatePriceActions();
  } catch (error) {
    if (operation !== detailRequest) return;
    status("detail-status", publicError(error), true);
  }
}

function selectProduct(product) {
  clearProduct();
  selectedProduct = product;
  renderSelectedProduct();
  updatePriceActions();
}
function renderSelectedProduct() {
  if (!selectedProduct) return;
  const product = selectedProduct;
  byId("selected-product").textContent = masterMode()
    ? product.name + " · " + product.variant + " · " + product.product_key
      + " · " + (validMasterCurrency() ? text("master-currency") : "moeda inválida") + " / " + product.unit
    : product.item_name + " · " + product.normalized_item_key + " · " + product.currency + " / " + product.unit;
}
function priceCard(row) {
  const result = node("article", undefined, "price-row");
  result.append(node("h4", row.place_name), node("p", row.currency + " " + row.amount + " / " + row.unit, "price-amount"));
  if (row.source_type === "ESTIMATED" || row.verification_status === "STALE"
      || !row.valid_until || Date.parse(row.valid_until) <= Date.now()) {
    result.append(node("p", row.source_type === "ESTIMATED" ? "Fonte estimada; não é preço confirmado."
      : "Observação histórica ou sem validade vigente; não é preço atual.", "notice"));
  }
  information(result, [["Chave", row.normalized_item_key], ["Estado", row.verification_status],
    ["Observado em", row.observed_at], ["Validade até", row.valid_until], ...sourceFields(row.source)]);
  return result;
}

pages.cities = pager("cities", city => card(city.name, cityIdentity(city),
  "Selecionar", () => selectCity(city), cityIdentity(city)));
pages.places = pager("places", place => card(place.name, place.distance_m == null
  ? place.source.name : Math.round(place.distance_m) + " m · " + place.source.name,
  "Ver detalhes", () => selectPlace(place)));
pages.products = pager("products", product => masterMode()
  ? card(product.name, product.variant + " · " + product.product_key + " / " + product.unit,
    "Selecionar produto mestre", () => selectProduct(product), product.variant + " / " + product.unit + " / " + product.product_key)
  : card(product.item_name, product.normalized_item_key + " · " + product.currency + " / " + product.unit,
    "Selecionar produto", () => selectProduct(product), product.normalized_item_key + " / " + product.currency + " / " + product.unit));
pages.compare = pager("compare", priceCard);
pages.history = pager("history", priceCard);

function searchCities() {
  cityRequest?.abort();
  cityRequest = null;
  selectedCity = null;
  byId("place-form").reset();
  byId("product-form").reset();
  clearPlace();
  clearProduct();
  byId("selected-city").textContent = "Selecione um município acima.";
  byId("place-fields").disabled = true;
  configureProductMode();
  pages.places.reset();
  pages.products.reset("Selecione um município acima.");
  pages.cities.search("cities", {q:text("city-query"), state_code:text("city-uf"), ibge_code:text("city-ibge")});
}

function categoryLabel(category) {
  const names = [category.name], visited = new Set([category.id]);
  let parent = category.parent_id;
  while (parent && !visited.has(parent) && names.length < 20) {
    const ancestor = loadedCategories.get(parent);
    if (!ancestor) {
      names.unshift("Subcategoria");
      break;
    }
    visited.add(parent);
    names.unshift(ancestor.name);
    parent = ancestor.parent_id;
  }
  return names.join(" / ");
}
async function loadCategories() {
  const button = byId("more-categories");
  const resultStatus = byId("categories-status");
  resultStatus.tabIndex = -1;
  // Disabling the focused button otherwise drops keyboard focus to the body.
  if (document.activeElement === button) resultStatus.focus();
  button.disabled = true;
  status("categories-status", "Consultando categorias…");
  try {
    const rows = await api("categories", {limit:100, offset:categoryOffset});
    if (!Array.isArray(rows)) throw new CatalogError("Resposta de categorias inesperada.");
    for (const category of rows) {
      if (loadedCategories.has(category.id)) continue;
      loadedCategories.set(category.id, category);
      const option = node("option", category.name);
      option.value = category.id;
      byId("place-category").append(option);
    }
    for (const option of byId("place-category").options) {
      const category = loadedCategories.get(option.value);
      if (category) option.textContent = categoryLabel(category);
    }
    categoryOffset += rows.length;
    button.disabled = rows.length < 100 || categoryOffset > 100000;
    status("categories-status", loadedCategories.size + " categorias carregadas."
      + (button.disabled ? "" : " Há mais páginas possíveis."));
  } catch (error) {
    status("categories-status", publicError(error), true);
    button.disabled = false;
  }
}
function clearGeo() {
  for (const id of ["lat", "lng", "radius"]) byId(id).value = "";
}
function searchPlaces() {
  if (!selectedCity) return;
  clearPlace();
  const latitude = text("lat"), longitude = text("lng"), radius = text("radius");
  if ([latitude, longitude, radius].some(Boolean) && ![latitude, longitude, radius].every(Boolean)) {
    pages.places.reset();
    status("places-status", "Informe latitude, longitude e raio juntos ou limpe os três campos.", true);
    return;
  }
  pages.places.search("places", {city_id:selectedCity.id, q:text("place-query"),
    category_id:text("place-category"), latitude, longitude, radius_m:radius});
}
function searchProducts() {
  if (!selectedCity) return;
  clearProduct();
  if (masterMode()) {
    pages.products.search("product-masters", {});
  } else {
    pages.products.search("products", {city_id:selectedCity.id, q:text("product-query")});
  }
}
function priceParams() {
  return {item_key:selectedProduct.normalized_item_key, currency:selectedProduct.currency, unit:selectedProduct.unit};
}
byId("city-form").addEventListener("submit", event => { event.preventDefault(); searchCities(); });
byId("place-form").addEventListener("submit", event => { event.preventDefault(); searchPlaces(); });
byId("product-form").addEventListener("submit", event => { event.preventDefault(); searchProducts(); });
byId("product-mode").addEventListener("change", () => {
  clearProduct();
  configureProductMode();
  searchProducts();
});
byId("master-currency").addEventListener("input", () => {
  pages.compare.reset();
  if (!validMasterCurrency()) status("compare-status", "Informe uma moeda com três letras ASCII maiúsculas.", true);
  renderSelectedProduct();
  updatePriceActions();
});
byId("more-categories").addEventListener("click", loadCategories);
byId("clear-geo").addEventListener("click", () => { clearGeo(); searchPlaces(); });
byId("compare-button").addEventListener("click", () => {
  if (!(selectedCity && selectedProduct)) return;
  if (masterMode()) {
    if (validMasterCurrency()) pages.compare.search("product-masters/" + encodeURIComponent(selectedProduct.id) + "/prices",
      {city_id:selectedCity.id, currency:text("master-currency")});
  } else {
    pages.compare.search("prices/compare", {city_id:selectedCity.id, ...priceParams()});
  }
});
byId("history-button").addEventListener("click", () => {
  if (!masterMode() && selectedPlace && selectedProduct) pages.history.search("places/" + encodeURIComponent(selectedPlace.id) + "/prices", priceParams());
});
searchCities();
loadCategories();
