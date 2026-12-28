import type { Page } from "@playwright/test";
import { API, expect, expectNoSideScroll, openLogin, SITE, test, watchOutside } from "../support/test";

/** O mesmo site, com PUBLIC_CALCULATOR_ENABLED=true. */
const ENABLED = `http://localhost:8082${SITE}`;
const PAGES = [
  ["/privacidade", "Política de Privacidade"],
  ["/termos", "Termos de Uso e Cookies"],
] as const;
/** Textos compridos de propósito, para testar a largura. */
const OPERATOR = {
  legal_operator_name: "Empresa de Exemplo Materiais e Reformas Residenciais Ltda.",
  legal_document: "CNPJ de exemplo",
  legal_contact_email: "contato-sobre-privacidade-e-protecao-de-dados@example.com",
  legal_contact_url: "https://example.com/um-projeto-de-exemplo-com-endereco-comprido/issues",
};

/** Troca só os campos informados na resposta do servidor. */
async function overrideConfig(page: Page, changes: object): Promise<void> {
  for (const path of ["/auth/config", "/legal"]) {
    await page.route(`**${API}${path}`, async (route) => {
      const response = await route.fetch();
      await route.fulfill({ response, json: { ...(await response.json()), ...changes } });
    });
  }
}

async function expectFooter(page: Page, where: string): Promise<void> {
  const links = page.getByRole("navigation", { name: "Informações legais" });
  await expect(links.getByRole("link", { name: "Privacidade" }), where).toHaveAttribute("href", `${SITE}/privacidade`);
  await expect(links.getByRole("link", { name: "Termos e cookies" }), where).toHaveAttribute("href", `${SITE}/termos`);
  await expectNoSideScroll(page, where);
}

test("privacidade e termos abrem sem conta, sem cookies e sem outros sites", async ({ page, context }) => {
  const outside = watchOutside(page);
  const sessionChecks: string[] = [];
  page.on("request", (request) => {
    if (request.url().endsWith("/auth/me")) sessionChecks.push(request.url());
  });

  for (const [path, title] of PAGES) {
    await page.goto(SITE + path);
    await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
    await expect(page.getByText(/^Versão vigente: \d{4}-\d{2}-\d{2}$/)).toBeVisible();
    // Sem LEGAL_*: texto neutro, sem rótulo vazio
    await expect(page.getByText("procure o administrador que forneceu o acesso")).toBeVisible();
    await expect(page.locator('a[href^="mailto:"]')).toHaveCount(0);
    await expect(page.getByText(/Responsável por este site:/)).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Ir para o login" })).toHaveAttribute("href", `${SITE}/login`);
    await expect(page.getByRole("link", { name: "Calculadora rápida" })).toHaveCount(0);
    await expectFooter(page, path);
  }
  await expect(page.getByRole("rowheader")).toHaveText(["calcmateriais_session"]);

  await page.getByRole("link", { name: "Privacidade", exact: true }).click();
  await page.waitForURL(`**${SITE}/privacidade`);
  await expect(page.getByText("não grava obras nem as medidas")).toBeVisible();
  await expect(page.getByText("Não há Google Analytics, Meta Pixel, anúncios")).toBeVisible();

  expect(await context.cookies(), "cookies sem login").toEqual([]);
  expect(sessionChecks, "consultas à sessão").toEqual([]);
  expect(outside, "pedidos a outros sites").toEqual([]);
});

test("responsável e contato aparecem quando configurados", async ({ page }) => {
  await overrideConfig(page, OPERATOR);
  for (const [path] of PAGES) {
    await page.goto(ENABLED + path);
    const article = page.getByRole("article");
    await expect(article).toContainText(`${OPERATOR.legal_operator_name} (${OPERATOR.legal_document})`);
    await expect(article.getByRole("link", { name: OPERATOR.legal_contact_email })).toHaveAttribute(
      "href",
      `mailto:${OPERATOR.legal_contact_email}`,
    );
    await expect(page.getByRole("contentinfo")).toContainText(OPERATOR.legal_operator_name);
    await expect(page.getByRole("contentinfo")).toContainText(OPERATOR.legal_contact_email);
    await expect(article.getByRole("link", { name: OPERATOR.legal_contact_url })).toBeVisible();
    const channel = page.getByRole("contentinfo").getByRole("link", { name: "Canal de contato" });
    await expect(channel).toHaveAttribute("href", OPERATOR.legal_contact_url);
    await expect(channel).toHaveAttribute("target", "_blank");
    await expect(channel).toHaveAttribute("rel", "noopener noreferrer");
    await expect(page.getByRole("link", { name: "Calculadora rápida" })).toHaveAttribute("href", `${SITE}/calcular`);
    await expectFooter(page, `${path} com responsável`);
  }
});

test("sem resposta do servidor, vale o texto padrão com um aviso; link perigoso não é criado", async ({ page, watcher }) => {
  watcher.allow(500, "/legal");
  await page.route(`**${API}/legal`, (route) => route.fulfill({ status: 500, json: { detail: "Erro" } }));
  await page.route(`**${API}/auth/config`, async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), legal_contact_url: "javascript:alert(1)" } });
  });
  for (const [path, title] of PAGES) {
    await page.goto(SITE + path);
    await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
    await expect(page.getByRole("article").getByRole("alert")).toContainText("Abaixo está o texto padrão do sistema");
    await expect(page.getByRole("heading", { name: /Uso do sistema|Seus direitos/ })).toBeVisible();
    await expect(page.getByText(/^Versão vigente: /)).toBeVisible();
    await expect(page.locator('a[href^="javascript:"]')).toHaveCount(0);
    await expect(page.getByText("Canal de contato")).toHaveCount(0);
    await expectNoSideScroll(page, `${path} sem resposta`);
  }
});

test("rodapé no login, na calculadora e dentro do sistema; só o cookie de sessão", async ({
  page, context, account, watcher, viewport,
}) => {
  const outside = watchOutside(page);
  await overrideConfig(page, OPERATOR);
  await openLogin(page, watcher);
  await expectFooter(page, "login");
  await page.goto(`${ENABLED}/calcular`);
  await expect(page.getByRole("heading", { name: "Calculadora rápida" })).toBeVisible();
  await expectFooter(page, "calcular");
  await expect(page.getByRole("contentinfo").getByRole("link", { name: "Privacidade", exact: true })).toHaveAttribute("target", "_blank");

  await account.signIn("sair");
  await page.goto(`${SITE}/obras`);
  await expect(page.getByRole("button", { name: "Nova obra" })).toBeVisible();
  await expect(page.getByRole("contentinfo")).toContainText(OPERATOR.legal_operator_name);
  await expectFooter(page, "obras");
  if (viewport!.width >= 768) {
    const box = await page.locator("header").getByRole("button", { name: "Sair" }).boundingBox();
    expect(box!.x + box!.width, "Sair, à direita").toBeLessThanOrEqual(viewport!.width);
  }
  const [cookie, ...others] = await context.cookies();
  expect(others, "outros cookies").toEqual([]);
  expect(cookie).toMatchObject({ name: "calcmateriais_session", httpOnly: true, sameSite: "Lax", path: SITE });
  const hours = (cookie.expires - Date.now() / 1000) / 3600;
  expect(hours, "validade em horas").toBeGreaterThan(7.9);
  expect(hours, "validade em horas").toBeLessThanOrEqual(8.01);

  // Quem já entrou volta para as obras, e não para o login
  await page.getByRole("contentinfo").getByRole("link", { name: "Termos e cookies" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Termos de Uso e Cookies" })).toBeVisible();
  await page.getByRole("link", { name: "Minhas obras" }).click();
  await expect(page.getByRole("button", { name: "Nova obra" })).toBeVisible();
  expect(outside, "pedidos a outros sites").toEqual([]);
});

test("cadastro só envia com o aceite marcado e mantém o que foi digitado", async ({ page, context, watcher }) => {
  watcher.allow(401, "/auth/me");
  await overrideConfig(page, { allow_public_registration: true });
  await page.goto(`${SITE}/cadastro`);
  const terms = page.getByRole("checkbox", {
    name: "Li e concordo com os Termos de Uso e estou ciente da Política de Privacidade.",
  });
  const submit = page.getByRole("button", { name: "Criar conta" });
  await expect(terms).not.toBeChecked();
  await page.getByLabel("Nome completo").fill("Pessoa Exemplo");
  await page.getByLabel("E-mail").fill("nova@example.com");
  await page.getByLabel("Senha", { exact: true }).fill("SenhaForte123!");
  await page.getByLabel("Confirmar senha").fill("SenhaForte123!");
  await expect(submit).toBeDisabled();
  await expectNoSideScroll(page, "cadastro");

  for (const [name, path, title] of [
    ["Termos de Uso", "/termos", "Termos de Uso e Cookies"],
    ["Política de Privacidade", "/privacidade", "Política de Privacidade"],
  ]) {
    const [tab] = await Promise.all([
      context.waitForEvent("page"),
      page.locator("form").getByRole("link", { name }).click(),
    ]);
    await expect(tab.getByRole("heading", { level: 1, name: title })).toBeVisible();
    expect(new URL(tab.url()).pathname).toBe(SITE + path);
    await tab.close();
  }
  await expect(terms).not.toBeChecked();
  await expect(page.getByLabel("Nome completo")).toHaveValue("Pessoa Exemplo");
  await expect(page.getByLabel("Senha", { exact: true })).toHaveValue("SenhaForte123!");

  // O cadastro está desligado no servidor dos testes: a recusa é simulada, com o formato real
  const message = "Para criar a conta, é preciso concordar com os Termos de Uso.";
  const sent: unknown[] = [];
  watcher.allow(422, "/auth/register");
  await page.route(`**${API}/auth/register`, async (route) => {
    sent.push(route.request().postDataJSON());
    await route.fulfill({
      status: 422,
      json: { detail: [{ type: "value_error", loc: ["body", "accepted_terms"], msg: `Value error, ${message}` }] },
    });
  });
  await terms.check();
  await submit.click();
  await expect(page.locator("form").getByRole("alert")).toHaveText(message);
  expect(sent).toEqual([
    { full_name: "Pessoa Exemplo", email: "nova@example.com", password: "SenhaForte123!", accepted_terms: true },
  ]);
  await expect(page.getByLabel("E-mail")).toHaveValue("nova@example.com");
  await expect(terms).toBeChecked();
});
