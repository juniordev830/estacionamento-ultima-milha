// Exercise pagination over loopback with fictitious catalog records only.
"use strict";
const assert = require("node:assert/strict");
const {createServer} = require("node:http");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {chromium} = require(process.env.CIDADE360_PLAYWRIGHT_MODULE || "playwright-core");
const root = join(__dirname, "../src/cidade360/web");
const files = {
  "/": ["index.html", "text/html"],
  "/catalog/catalog.css": ["catalog.css", "text/css"],
  "/catalog/catalog.js": ["catalog.js", "application/javascript"],
};
const records = Array.from({length:14}, (_, index) => ({
  id: String(index + 1), name: index === 13 ? "Outra demonstração" : "Cidade fictícia " + (index + 1),
  state_code: "RN", ibge_code: null,
}));
let failed = false, categoriesFailed = false;
const categories = Array.from({length:101}, (_, index) => ({
  id: "category-" + index, name: "Categoria fictícia " + (index + 1), parent_id:null,
}));
const server = createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  if (files[url.pathname]) {
    const [name, mime] = files[url.pathname];
    res.writeHead(200, {"Content-Type": mime});
    return res.end(readFileSync(join(root, name)));
  }
  if (url.pathname === "/api/v1/categories") {
    const offset = Number(url.searchParams.get("offset"));
    if (offset === 100 && !categoriesFailed) {
      categoriesFailed = true;
      res.writeHead(503);
      return res.end("{}");
    }
    return res.end(JSON.stringify(categories.slice(offset, offset + 100)));
  }
  if (url.pathname === "/api/v1/cities") {
    const offset = Number(url.searchParams.get("offset"));
    if (offset === 12 && !failed) {
      failed = true;
      res.writeHead(503);
      return res.end("{}");
    }
    const query = url.searchParams.get("q") || "";
    const selected = records.filter(city => city.name.includes(query));
    return res.end(JSON.stringify(selected.slice(offset, offset + 12)));
  }
  res.writeHead(404);
  res.end();
});
(async () => {
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const origin = "http://127.0.0.1:" + server.address().port;
  let browser;
  try {
    browser = await chromium.launch({executablePath:process.env.CIDADE360_CHROMIUM_PATH});
    for (const width of [390,1366]) {
      failed = false;
      categoriesFailed = false;
      const page = await browser.newPage({viewport:{width,height:900}});
      const requests = [], external = [], errors = [];
      await page.route("**/*", route => {
        if (new URL(route.request().url()).origin === origin) return route.continue();
        external.push(route.request().url());
        return route.abort();
      });
      page.on("pageerror", error => errors.push(String(error)));
      page.on("request", request => {
        if (request.url().includes("/api/v1/cities?")) requests.push(new URL(request.url()));
      });
      const status = text => page.waitForFunction(value =>
        document.getElementById("cities-status").textContent.includes(value), text);
      await page.goto(origin);
      await status("12 resultado");
      await page.locator("#city-query").fill("fictícia");
      await page.getByRole("button", {name:"Buscar cidades"}).click();
      await status("12 resultado");
      const pagination = page.locator("#cities-pages");
      const next = pagination.getByRole("button", {name:"Próxima"});
      await next.focus();
      await next.press("Enter");
      await status("Catálogo indisponível");
      assert.equal(await page.evaluate(() => document.activeElement.id), "cities-status",
        "Keyboard focus must remain in the results region when pagination disables controls");
      assert.equal(await page.locator("#cities-list .card").count(), 0);
      const retry = pagination.getByRole("button", {name:"Tentar novamente"});
      await retry.waitFor({state:"visible", timeout:2000});
      await retry.focus();
      await retry.press("Enter");
      await status("1 resultado");
      assert.equal(await page.evaluate(() => document.activeElement.id), "cities-status");
      await page.keyboard.press("Tab");
      assert.match(await page.evaluate(() => document.activeElement.getAttribute("aria-label")), /Cidade fictícia 13/);
      assert.match(await page.locator("#cities-list").innerText(), /Cidade fictícia 13/);
      assert.deepEqual(requests.map(url => [
        url.searchParams.get("offset"), url.searchParams.get("q"),
      ]), [["0",null],["0","fictícia"],["12","fictícia"],["12","fictícia"]]);
      assert.equal(await retry.isVisible(), false);
      assert.equal(await pagination.getByRole("button",{name:"Próxima"}).isDisabled(),true);
      await page.locator("#city-query").fill("nenhum");
      await page.getByRole("button",{name:"Buscar cidades"}).click();
      await status("Nenhum resultado");
      assert.equal(await retry.isVisible(),false);
      assert.equal(await pagination.getByRole("button",{name:"Anterior"}).isDisabled(),true);
      // Category pagination disables its button while loading. Keep keyboard focus
      // on the status even on failure and final page, and announce the final count.
      await page.locator("#city-query").fill("fictícia");
      await page.getByRole("button",{name:"Buscar cidades"}).click();
      await status("12 resultado");
      await page.locator("#cities-list .card button").first().click();
      const more = page.locator("#more-categories");
      await more.focus();
      await more.press("Enter");
      await page.waitForFunction(() => document.getElementById("categories-status").textContent.includes("Catálogo indisponível"));
      assert.equal(await page.evaluate(() => document.activeElement.id),"categories-status");
      await more.focus();
      await more.press("Enter");
      await page.waitForFunction(() => document.querySelectorAll("#place-category option").length === 102);
      assert.equal(await page.evaluate(() => document.activeElement.id),"categories-status");
      assert.match(await page.locator("#categories-status").innerText(), /101 categorias carregadas/);
      assert.equal(await more.isDisabled(),true);
      assert.equal(await new Set(await page.locator("#place-category option").evaluateAll(options => options.map(o => o.value))).size,102);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),true);
      assert.deepEqual(external,[]);
      assert.deepEqual(errors,[]);
      await page.close();
      console.log(width + "px: retry preserves offset, no stale rows, correct empty state, category focus and final count");
    }
  } finally {
    await browser?.close();
    await new Promise(resolve => server.close(resolve));
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
