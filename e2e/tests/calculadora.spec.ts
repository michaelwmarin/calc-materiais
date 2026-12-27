import type { Page } from "@playwright/test";
import { API, expect, expectNoSideScroll, openLogin, SITE, test } from "../support/test";

/** O mesmo site, com PUBLIC_CALCULATOR_ENABLED=true. */
const ENABLED = `http://localhost:8082${SITE}`;
const LINK = "Testar calculadora rápida (1 cômodo)";

test("desligada: sem link no login e aviso em /calcular", async ({ page, watcher }) => {
  await openLogin(page, watcher);
  await expect(page.getByRole("link", { name: LINK })).toHaveCount(0);

  await page.goto(`${SITE}/calcular`);
  await expect(page.getByRole("heading", { name: "Calculadora rápida desativada" })).toBeVisible();
  await expect(page.locator("form")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Ir para o login" })).toHaveAttribute("href", `${SITE}/login`);
  await expectNoSideScroll(page, "calculadora desligada");
  expect((await page.request.post(`${API}/public/calculate`, { data: { name: "x", length_m: 1 } })).status()).toBe(404);
});

test("ligada: calcula sem login e preserva os campos quando falha", async ({ page, watcher }) => {
  await openLogin(page, watcher, ENABLED);
  const link = page.getByRole("link", { name: LINK });
  const submitBox = await page.getByRole("button", { name: "Entrar" }).boundingBox();
  const linkBox = await link.boundingBox();
  expect(linkBox!.y, "link abaixo de Entrar").toBeGreaterThanOrEqual(submitBox!.y + submitBox!.height);
  await expectNoSideScroll(page, "login com o link");
  await link.click();
  await page.waitForURL(`${ENABLED}/calcular`);

  const calculate = page.getByRole("button", { name: "Calcular materiais" });
  const result = page.getByRole("region", { name: "Materiais do cômodo" });
  await page.getByLabel("Nome do cômodo / superfície *").fill("Banheiro");
  await page.getByLabel("Largura (m)").fill("4");
  await page.getByLabel("Comprimento (m)").fill("5");
  await page.getByRole("checkbox", { name: "A. Alvenaria" }).check();
  await page.getByRole("checkbox", { name: "G. Forro de Drywall" }).check();
  await expectNoSideScroll(page, "formulário da calculadora");
  await calculate.click();

  for (const stage of [/^Alvenaria/, "Forro e Drywall", "Pintura"]) {
    await expect(result.getByRole("heading", { name: stage })).toBeVisible();
  }
  await expect(result).toContainText("Não substitui projeto");
  await expectNoSideScroll(page, "resultado da calculadora");

  await page.getByLabel("Comprimento (m)").fill("6");
  await expect(result).toContainText("Os campos mudaram depois deste resultado");
  for (const [status, message] of [
    [500, /não conseguiu calcular agora.*Seus dados continuam/],
    [429, /Muitos cálculos em pouco tempo.*Aguarde um minuto.*Seus dados continuam/],
  ] as const) {
    await test.step(`${status} simulado`, async () => {
      watcher.allow(status, "/public/calculate");
      await page.route("**/public/calculate", (route) => route.fulfill({ status, body: "falha simulada" }), { times: 1 });
      await calculate.click();
      await expect(page.locator("main form").getByRole("alert")).toHaveText(message);
      await expectFields(page);
      await expectNoSideScroll(page, `erro ${status}`);
    });
  }

  await calculate.click();
  await expect(page.locator("main form").getByRole("alert")).toHaveCount(0);
  await expect(result).not.toContainText("mudaram depois");
  await expectFields(page);
});

async function expectFields(page: Page): Promise<void> {
  await expect(page.getByLabel("Nome do cômodo / superfície *")).toHaveValue("Banheiro");
  await expect(page.getByLabel("Largura (m)")).toHaveValue("4");
  await expect(page.getByLabel("Comprimento (m)")).toHaveValue("6");
  await expect(page.getByRole("checkbox", { name: "A. Alvenaria" })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: "G. Forro de Drywall" })).toBeChecked();
}
