// Run the local catalog over real HTTP against a seeded disposable PostGIS DB.
"use strict";
const assert = require("node:assert/strict");
const {chromium} = require(process.env.CIDADE360_PLAYWRIGHT_MODULE || "playwright-core");
const base = process.env.CIDADE360_WEB_BASE || "http://127.0.0.1:8765";
assert.match(base, /^http:\/\/127\.0\.0\.1:[0-9]+$/);
assert.ok(process.env.CIDADE360_CHROMIUM_PATH, "Provide a trusted local Chromium executable.");
const screenshotDir = process.env.CIDADE360_SCREENSHOT_DIR;

async function status(page, id, text) {
  await page.waitForFunction(({id, text}) => document.getElementById(id).textContent.includes(text), {id, text});
}
async function noOverflow(page) {
  const dimensions = await page.evaluate(() => ({width:document.documentElement.clientWidth,
    content:document.documentElement.scrollWidth}));
  assert.ok(dimensions.content <= dimensions.width, JSON.stringify(dimensions));
}
async function verifyViewport(browser, viewport, label) {
  const context = await browser.newContext({viewport});
  const page = await context.newPage();
  const external = [], errors = [], requests = [];
  page.on("request", request => {
    if (!request.url().startsWith(base + "/")) external.push(request.url());
    requests.push(request.url());
  });
  page.on("pageerror", error => errors.push(String(error)));
  await page.goto(base);
  await status(page, "cities-status", "12 resultado");
  await noOverflow(page);
  await page.locator("#city-query").fill("Paginacao");
  await page.getByRole("button", {name:"Buscar cidades"}).click();
  await status(page, "cities-status", "12 resultado");
  await page.locator("#cities-list .card").filter({hasText:"Paginacao fictícia 01"}).waitFor();
  await page.locator("#cities-pages button[data-page='1']").click();
  await status(page, "cities-status", "1 resultado(s)");
  assert.match(await page.locator("#cities-list").innerText(), /Paginacao fictícia 13/);
  await page.locator("#cities-pages button[data-page='-1']").click();
  await status(page, "cities-status", "12 resultado");
  assert.match(await page.locator("#cities-list").innerText(), /Paginacao fictícia 01/);
  await page.locator("#city-query").fill("");
  await page.locator("#city-ibge").fill("9900004");
  await page.getByRole("button", {name:"Buscar cidades"}).click();
  await status(page, "cities-status", "1 resultado(s)");
  assert.match(await page.locator("#cities-list").innerText(), /Serra Fictícia/);
  await page.locator("#city-ibge").fill("");

  await page.locator("#city-query").fill("Lagoa");
  await page.locator("#city-uf").fill("RN");
  await page.getByRole("button", {name:"Buscar cidades"}).click();
  await status(page, "cities-status", "2 resultado");
  await page.locator("#cities-list .card button").first().click();
  await status(page, "places-status", "3 resultado");
  assert.match(await page.locator("#selected-city").innerText(), /Lagoa Fictícia \/ RN/);
  await page.locator("#place-category").selectOption({label:"Cafés fictícios"});
  await page.getByRole("button", {name:"Buscar lugares"}).click();
  await status(page, "places-status", "2 resultado");
  await page.locator(".geo summary").click();
  await page.locator("#lat").fill("-5");
  const before = requests.filter(url => url.includes("/api/v1/places?")).length;
  await page.getByRole("button", {name:"Buscar lugares"}).click();
  await status(page, "places-status", "Informe latitude");
  assert.equal(requests.filter(url => url.includes("/api/v1/places?")).length, before);
  await page.locator("#lng").fill("-35");
  await page.locator("#radius").fill("1000");
  await page.getByRole("button", {name:"Buscar lugares"}).click();
  await status(page, "places-status", "1 resultado");
  assert.match(await page.locator("#places-list").innerText(), /Café perto/);
  assert.doesNotMatch(await page.locator("#places-list").innerText(), /Café longe/);
  await page.getByRole("button", {name:"Limpar coordenadas"}).click();
  await status(page, "places-status", "2 resultado");
  assert.equal(await page.locator("#lat").inputValue(), "");
  await page.getByRole("button", {name:"Ver detalhes: Café perto"}).click();
  await status(page, "detail-status", "Café perto");
  assert.match(await page.locator("#place-detail").innerText(), /Fonte teste/);
  assert.match(await page.locator("#place-detail").innerText(), /Atualizado em/);

  await page.locator("#product-query").fill("cafe");
  await page.getByRole("button", {name:"Buscar produtos"}).click();
  await status(page, "products-status", "3 resultado");
  await page.locator("#products-list .card").filter({hasText:"cafe · BRL / unidade"}).locator("button").click();
  await page.getByRole("button", {name:"Comparar no município"}).click();
  await status(page, "compare-status", "2 resultado");
  const amounts = await page.locator("#compare-list .price-amount").allTextContents();
  assert.deepEqual(amounts, ["BRL 4.90 / unidade", "BRL 5.90 / unidade"]);
  await page.getByRole("button", {name:"Histórico do lugar selecionado"}).click();
  await status(page, "history-status", "4 resultado");
  const history = await page.locator("#history-list").innerText();
  assert.match(history, /ESTIMATED/);
  assert.match(history, /STALE/);
  await noOverflow(page);
  if (screenshotDir) await page.screenshot({path:screenshotDir + "/" + label + ".png", fullPage:true});

  // Selecting another municipality invalidates stale price and detail context.
  await page.locator("#cities-list .card button").nth(1).click();
  await status(page, "places-status", "1 resultado");
  assert.equal(await page.locator("#compare-list .price-row").count(), 0);
  assert.equal(await page.locator("#history-list .price-row").count(), 0);
  assert.equal(await page.locator("#place-detail").innerText(), "");
  assert.equal(await page.locator("#history-button").isDisabled(), true);

  // A hostile value must be literal text, never executable markup.
  await page.route("**/api/v1/cities?*", async route => {
    const response = await route.fetch();
    const rows = await response.json();
    rows[0].name = '<img src=x onerror="window.__catalogXss=1">';
    await route.fulfill({response, json:rows});
  });
  await page.locator("#city-query").fill("Lagoa");
  await page.getByRole("button", {name:"Buscar cidades"}).click();
  await status(page, "cities-status", "2 resultado");
  assert.match(await page.locator("#cities-list").innerText(), /<img src=x/);
  assert.equal(await page.locator("#cities-list img").count(), 0);
  assert.equal(await page.evaluate(() => window.__catalogXss), undefined);
  await page.unroute("**/api/v1/cities?*");

  await page.locator("#city-query").fill("nenhum município fictício");
  await page.getByRole("button", {name:"Buscar cidades"}).click();
  await status(page, "cities-status", "Nenhum resultado");
  assert.equal(await page.locator("#cities-list .card").count(), 0);
  assert.equal(await page.locator("#place-query").isDisabled(), true);
  await page.route("**/api/v1/cities?*", route => route.fulfill({status:503, json:{error:{code:"FIXTURE"}}}));
  await page.getByRole("button", {name:"Buscar cidades"}).click();
  await status(page, "cities-status", "Catálogo indisponível");
  assert.equal(await page.locator("#cities-list .card").count(), 0);
  await noOverflow(page);
  assert.deepEqual(external, []);
  assert.deepEqual(errors, []);
  console.log(label + ": catalog, filters, radius, detail, compare, history, stale state, XSS, empty, unavailable and no external requests verified");
  await context.close();
}

async function verifyPilotViewport(browser, viewport, label) {
  const context = await browser.newContext({viewport});
  const page = await context.newPage();
  const external = [], errors = [];
  page.on("request", request => {
    if (!request.url().startsWith(base + "/")) external.push(request.url());
  });
  page.on("pageerror", error => errors.push(String(error)));
  await page.goto(base);
  await page.locator("#city-query").fill("Lagoa");
  await page.locator("#city-uf").fill("RN");
  await page.getByRole("button", {name:"Buscar cidades"}).click();
  await status(page, "cities-status", "2 resultado");
  await page.locator("#cities-list .card button").first().click();
  await page.locator("#place-category option").filter({hasText:"Alimentação / Cafeterias"}).waitFor({state:"attached"});
  await page.locator("#place-category").selectOption({label:"Alimentação / Cafeterias"});
  await page.getByRole("button", {name:"Buscar lugares"}).click();
  await status(page, "places-status", "1 resultado");
  await page.getByRole("button",{name:"Ver detalhes: Lugar piloto fictício"}).click();
  await status(page,"detail-status","Lugar piloto fictício");
  const detail=await page.locator("#place-detail").innerText();
  assert.match(detail,/Fonte piloto fictícia/);
  assert.match(detail,/https:\/\/example\.invalid\/terms/);
  assert.doesNotMatch(detail,/Apenas revisão de fixture/);
  await page.locator("#product-query").fill("produto-piloto");
  await page.getByRole("button",{name:"Buscar produtos"}).click();
  await status(page,"products-status","1 resultado");
  await page.locator("#products-list .card button").click();
  await page.getByRole("button",{name:"Comparar no município"}).click();
  await status(page,"compare-status","1 resultado");
  assert.deepEqual(await page.locator("#compare-list .price-amount").allTextContents(),["BRL 12.34 / unidade"]);
  await noOverflow(page);
  assert.deepEqual(external,[]);
  assert.deepEqual(errors,[]);
  console.log(label+": hierarchical pilot category and reviewed source → published place → 12.34 observation verified");
  await context.close();
}

async function verifyMasterViewport(browser, viewport, label) {
  const context = await browser.newContext({viewport});
  const page = await context.newPage();
  const external = [], errors = [], requests = [];
  page.on("request", request => {
    if (!request.url().startsWith(base + "/")) external.push(request.url());
    requests.push(request.url());
  });
  page.on("pageerror", error => errors.push(String(error)));
  await page.goto(base);
  await page.locator("#city-query").fill("Cidade mestre fictícia");
  await page.getByRole("button", {name:"Buscar cidades"}).click();
  await status(page,"cities-status","1 resultado");
  await page.locator("#cities-list .card button").click();
  await status(page,"places-status","3 resultado");
  await status(page,"product-mode-note","Modo legado");
  assert.equal(await page.locator("#product-mode").inputValue(),"observed");
  const mode = page.getByLabel("Modo de comparação");
  await mode.selectOption("master");
  await status(page,"products-status","1 resultado");
  await status(page,"product-mode-note","Modo mestre");
  assert.match(await page.locator("#products-list").innerText(), /200 mL sem adicionais/);
  assert.doesNotMatch(await page.locator("#products-list").innerText(), /Mestre pendente/);
  assert.equal(await page.locator("#history-panel").isVisible(), false);
  assert.equal(await page.locator("#history-button").isVisible(), false);
  assert.equal(await page.locator("#product-query").isVisible(), false);
  await page.getByRole("button",{name:/Selecionar produto mestre:/}).click();
  await status(page,"selected-product","BRL / unidade");
  const compare = page.getByRole("button",{name:"Comparar no município"});
  await compare.click();
  await status(page,"compare-status","2 resultado");
  assert.deepEqual(await page.locator("#compare-list .price-amount").allTextContents(),
    ["BRL 4.90 / unidade","BRL 5.10 / unidade"]);
  const rows = await page.locator("#compare-list").innerText();
  assert.match(rows,/Segunda fonte fictícia/);
  assert.match(rows,/cafe-a/);
  assert.doesNotMatch(rows,/Fonte sem equivalência/);
  assert.doesNotMatch(rows,/Lugar preço vencido/);

  const currency = page.getByLabel("Moeda (3 letras)");
  await currency.fill("US");
  await status(page,"compare-status","três letras");
  assert.equal(await compare.isDisabled(),true);
  assert.equal(await page.locator("#compare-list .price-row").count(),0);
  await currency.fill("USD");
  await compare.click();
  await status(page,"compare-status","1 resultado");
  assert.deepEqual(await page.locator("#compare-list .price-amount").allTextContents(),["USD 0.10 / unidade"]);
  await currency.fill("EUR");
  await compare.click();
  await status(page,"compare-status","Nenhum resultado");
  assert.equal(await page.locator("#compare-list .price-row").count(),0);

  // Transport failure is distinct from empty data; existing rows are cleared.
  await page.route("**/api/v1/product-masters/*/prices?*",route =>
    route.fulfill({status:503,json:{error:{code:"FIXTURE"}}}));
  await compare.click();
  await status(page,"compare-status","Catálogo indisponível");
  assert.equal(await page.locator("#compare-list .price-row").count(),0);
  await page.unroute("**/api/v1/product-masters/*/prices?*");

  // Delay a valid comparison; changing currency must invalidate the in-flight result.
  let release, started;
  const pending = new Promise(resolve => { started=resolve; });
  const delay = new Promise(resolve => { release=resolve; });
  await page.route("**/api/v1/product-masters/*/prices?*",async route => {
    const response=await route.fetch();
    started();
    await delay;
    try { await route.fulfill({response}); } catch (error) {
      // The client cancelled this request; no stale result may render.
      if (!/aborted|closed|interception|Invalid InterceptionId/i.test(String(error))) throw error;
    }
  });
  await currency.fill("BRL");
  await compare.click();
  await pending;
  await currency.fill("USD");
  release();
  await page.unrouteAll({behavior:"wait"});
  assert.equal(await page.locator("#compare-list .price-row").count(),0);
  await status(page,"selected-product","USD / unidade");
  await compare.click();
  await status(page,"compare-status","1 resultado");
  assert.deepEqual(await page.locator("#compare-list .price-amount").allTextContents(),["USD 0.10 / unidade"]);

  // Changing mode clears results, restores legacy history and uses legacy endpoint.
  await mode.selectOption("observed");
  await status(page,"product-mode-note","Modo legado");
  assert.equal(await page.locator("#compare-list .price-row").count(),0);
  assert.equal(await page.locator("#history-panel").isVisible(),true);
  await page.locator("#product-query").fill("cafe");
  await page.getByRole("button",{name:"Buscar produtos"}).click();
  await status(page,"products-status","4 resultado");
  await page.locator("#products-list .card").filter({hasText:"cafe · BRL / unidade"}).locator("button").click();
  await compare.click();
  await status(page,"compare-status","2 resultado");
  assert.deepEqual(await page.locator("#compare-list .price-amount").allTextContents(),["BRL 4.90 / unidade","BRL 5.90 / unidade"]);
  await mode.selectOption("master");
  await status(page,"products-status","1 resultado");
  await page.getByRole("button",{name:/Selecionar produto mestre:/}).click();
  await page.locator("#city-query").fill("Serra Fictícia");
  await page.getByRole("button",{name:"Buscar cidades"}).click();
  await status(page,"cities-status","1 resultado");
  assert.equal(await compare.isDisabled(),true);
  await page.locator("#cities-list .card button").click();
  assert.equal(await mode.inputValue(),"observed");
  await mode.selectOption("master");
  await status(page,"products-status","1 resultado");
  await page.getByRole("button",{name:/Selecionar produto mestre:/}).click();
  await compare.click();
  await status(page,"compare-status","Nenhum resultado");
  assert.equal(await page.locator("#compare-list .price-row").count(),0);
  assert.ok(requests.some(url=>url.includes("/api/v1/product-masters/") && url.includes("currency=USD")));
  assert.ok(requests.some(url=>url.includes("/api/v1/prices/compare?")));
  await noOverflow(page);
  assert.deepEqual(external,[]);
  assert.deepEqual(errors,[]);
  console.log(label+": reviewed master, variant, exact municipality/currency, empty, error, stale response cancellation, legacy mode and no external requests verified");
  await context.close();
}

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CIDADE360_CHROMIUM_PATH,
    headless:true, args:["--no-sandbox", "--disable-dev-shm-usage"]});
  try {
    const verify = process.argv.includes("--master-catalog") ? verifyMasterViewport
      : process.argv.includes("--pilot-catalog") ? verifyPilotViewport : verifyViewport;
    await verify(browser, {width:1366,height:900}, "desktop");
    await verify(browser, {width:390,height:844}, "mobile");
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
