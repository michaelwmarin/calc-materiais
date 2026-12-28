import type { Page } from "@playwright/test";
import { API, expect, expectNoSideScroll, SITE, test, watchOutside } from "../support/test";

// Os textos legais são de todo o site: este arquivo roda sozinho, uma tela por vez (veja playwright.config.ts)

const SCRIPT = "<script>window.__xss=1</script>";
const IMAGE = "<img src=x onerror=window.__xss=1>";
const CUSTOM = {
  name: "Projeto de Exemplo para Materiais e Reformas Residenciais (sem fins comerciais)",
  url: "https://example.com/projeto-de-exemplo/issues",
  version: "2031-05-06",
};
const TERMS_FACTS = "Cookies e dados técnicos do sistema";

test.afterEach(async ({ account, api }) => {
  await account.signIn("sair");
  await api.put("/settings/legal", {});
});

async function openPanel(page: Page) {
  await page.goto(`${SITE}/configuracoes`);
  await page.getByRole("button", { name: /^Termos/ }).click();
  await expect(page.getByRole("heading", { name: "Termos e Privacidade" })).toBeVisible();
  const section = page.getByRole("region", { name: "Termos e Privacidade" });
  return {
    section,
    name: section.getByLabel("Nome do responsável / projeto"),
    email: section.getByLabel("E-mail de contato"),
    url: section.getByLabel("Link de contato / repositório (opcional)"),
    document: section.getByLabel("Documento (opcional — CPF/CNPJ)"),
    version: section.getByLabel("Versão dos termos"),
    terms: section.getByLabel("Texto de Termos de Uso"),
    privacy: section.getByLabel("Texto de Política de Privacidade"),
    save: section.getByRole("button", { name: "Salvar", exact: true }),
    preset: section.getByRole("button", { name: "Carregar modelo open source" }),
    clear: section.getByRole("button", { name: "Limpar personalização" }),
  };
}

test("administrador publica o modelo open source; HTML digitado aparece como texto", async ({
  page, context, account, api, viewport,
}) => {
  const outside = watchOutside(page);
  await account.signIn("sair");
  const panel = await openPanel(page);
  await expect(panel.section).toContainText("Estes campos são públicos");
  await expect(panel.section).toContainText("HTML não é executado");
  await expect(panel.section).toContainText(/vale o valor do servidor: \d{4}-\d{2}-\d{2}/);
  await expect(panel.section.getByRole("link", { name: "Ver /termos" })).toHaveAttribute("href", `${SITE}/termos`);
  await expect(panel.section.getByRole("link", { name: "Ver /privacidade" })).toHaveAttribute("target", "_blank");
  await expectNoSideScroll(page, "painel vazio");
  if (viewport!.width >= 768) {
    const box = await page.locator("header").getByRole("button", { name: "Sair" }).boundingBox();
    expect(box!.x + box!.width, "Sair, à direita").toBeLessThanOrEqual(viewport!.width);
  }

  await test.step("o modelo preenche os campos e não salva", async () => {
    await panel.preset.click();
    await expect(page.getByRole("alertdialog")).toHaveCount(0);
    await expect(panel.name).toHaveValue("CalcMateriais (projeto open source — uso sem fins comerciais)");
    await expect(panel.document).toHaveValue("");
    await expect(panel.terms).toHaveValue(/## Código aberto/);
    await expect(panel.privacy).toHaveValue(/## Seus direitos/);
    await expect(panel.section).toContainText("Há alterações não salvas.");
    expect((await api.get("/legal")).has_custom_terms, "ainda não publicado").toBe(false);
  });

  await test.step("carregar de novo avisa antes de trocar o que foi digitado", async () => {
    await panel.name.fill("Nome digitado");
    await panel.preset.click();
    const dialog = page.getByRole("alertdialog");
    await expect(dialog).toContainText("Há alterações não salvas");
    await expectNoSideScroll(page, "aviso do modelo");
    await dialog.getByRole("button", { name: "Cancelar" }).click();
    await expect(panel.name).toHaveValue("Nome digitado");
    await panel.preset.click();
    await dialog.getByRole("button", { name: "Carregar modelo" }).click();
    await expect(panel.name).toHaveValue(/^CalcMateriais/);
  });

  const preset = { terms: await panel.terms.inputValue(), privacy: await panel.privacy.inputValue() };
  await panel.name.fill(CUSTOM.name);
  await panel.url.fill(CUSTOM.url);
  await expect(panel.section).toContainText("O texto mudou, mas a versão não");
  await panel.version.fill(CUSTOM.version);
  await expect(panel.section).not.toContainText("O texto mudou, mas a versão não");
  await panel.terms.fill(`${preset.terms}\n\n${SCRIPT}\n\n## ${IMAGE}\n\n- ${IMAGE}`);
  await panel.privacy.fill(`${preset.privacy}\n\n${SCRIPT}`);

  await test.step("trocar de aba não apaga o que foi digitado", async () => {
    await page.getByRole("button", { name: /^SMTP/ }).click();
    await expect(panel.section).toBeHidden();
    await page.getByRole("button", { name: /^Termos/ }).click();
    await expect(panel.name).toHaveValue(CUSTOM.name);
  });

  await test.step("salvar, com um clique duplo", async () => {
    let calls = 0;
    await page.route(`**${API}/settings/legal`, async (route) => {
      calls += 1;
      await new Promise((resolve) => setTimeout(resolve, 500));
      await route.continue();
    });
    await panel.save.dblclick();
    await expect(panel.section.getByRole("status")).toContainText("Alterações salvas");
    expect(calls, "pedidos enviados").toBe(1);
    await page.unroute(`**${API}/settings/legal`);
    // O rodapé da própria tela muda sem recarregar
    await expect(page.getByRole("contentinfo")).toContainText(CUSTOM.name);
    await expectNoSideScroll(page, "painel salvo");
  });

  // Outra aba do mesmo navegador, sem a sessão
  await context.clearCookies();
  for (const [path, subtitle] of [
    ["/termos", "Código aberto"],
    ["/privacidade", "Seus direitos"],
  ]) {
    await page.goto(SITE + path);
    const article = page.getByRole("article");
    await expect(article.getByRole("heading", { level: 2, name: subtitle })).toBeVisible();
    await expect(article.getByText(`Versão vigente: ${CUSTOM.version}`)).toBeVisible();
    await expect(article.getByText(SCRIPT, { exact: true })).toBeVisible();
    await expect(article.locator("script, img, iframe"), "nenhuma tag criada pelo texto").toHaveCount(0);
    expect(await article.locator("li").count(), "itens de lista").toBeGreaterThan(5);
    expect(await page.evaluate(() => (window as { __xss?: number }).__xss), "script não executado").toBeUndefined();

    // Responsável e fatos técnicos, depois do texto do painel
    await expect(article).toContainText(`Responsável por este site: ${CUSTOM.name}`);
    await expect(article.getByRole("heading", { level: 2 }).last()).toHaveText(TERMS_FACTS);
    await expect(article.getByRole("rowheader")).toHaveText(["calcmateriais_session"]);
    await expect(article).toContainText("Não há rastreadores, anúncios");
    await expect(article).toContainText("não grava obras nem as medidas");

    const footer = page.getByRole("contentinfo");
    await expect(footer).toContainText(CUSTOM.name);
    const channel = footer.getByRole("link", { name: "Canal de contato" });
    await expect(channel).toHaveAttribute("href", CUSTOM.url);
    await expect(channel).toHaveAttribute("target", "_blank");
    await expect(channel).toHaveAttribute("rel", "noopener noreferrer");
    await expectNoSideScroll(page, `${path} personalizada`);
  }
  await page.goto(`${SITE}/termos`);
  await expect(page.getByRole("heading", { level: 2, name: IMAGE })).toBeVisible();
  await expect(page.locator("article li").filter({ hasText: IMAGE })).toBeVisible();
  expect(await context.cookies(), "cookies sem login").toEqual([]);

  await test.step("rótulo da Auditoria", async () => {
    await account.signIn("sair");
    await page.goto(`${SITE}/configuracoes`);
    await page.getByRole("button", { name: "Auditoria" }).click();
    const loaded = page.waitForResponse((r) => r.url().includes("event_type=legal_settings_updated"));
    await page.getByLabel("Evento").selectOption("legal_settings_updated");
    await loaded;
    const entry = page
      .locator("main li, main tr")
      .filter({ hasText: "Termos e privacidade atualizados", visible: true })
      .filter({ hasText: CUSTOM.version })
      .first();
    await expect(async () => {
      if (!(await entry.isVisible())) await page.getByRole("button", { name: "Atualizar" }).click();
      await expect(entry).toBeVisible({ timeout: 1_000 });
    }).toPass({ timeout: 10_000 });
    await expect(entry).toContainText("terms_body");
    await expect(entry).not.toContainText("window.__xss");
    await expect(entry).not.toContainText(CUSTOM.name);
    await expectNoSideScroll(page, "auditoria");
  });
  expect(outside, "pedidos a outros sites").toEqual([]);
});

test("erros mantêm os campos, e limpar volta ao texto padrão", async ({ page, account, api, watcher }) => {
  await account.signIn("sair");
  const panel = await openPanel(page);
  await panel.name.fill("Projeto Exemplo");
  await panel.terms.fill("Texto próprio dos termos.");

  // Recusa verdadeira do servidor
  watcher.allow(422, "/settings/legal");
  await panel.url.fill("javascript:alert(1)");
  await panel.save.click();
  const alert = panel.section.getByRole("alert");
  await expect(alert).toHaveText("Informe um link de contato completo, começando com https:// ou http://.");
  await expect(panel.url).toHaveValue("javascript:alert(1)");
  await panel.url.fill("");

  for (const [status, message] of [
    [400, "Pedido recusado."],
    [403, "Origem da requisição não autorizada."],
    [429, "Aguarde um minuto"],
    [500, "Não foi possível salvar."],
  ] as const) {
    watcher.allow(status, "/settings/legal");
    await page.route(`**${API}/settings/legal`, (route) => route.fulfill({ status, json: { detail: message } }));
    await panel.save.click();
    await expect(alert, String(status)).toContainText(message);
    await expect(panel.name).toHaveValue("Projeto Exemplo");
    await expect(panel.terms).toHaveValue("Texto próprio dos termos.");
    await page.unroute(`**${API}/settings/legal`);
  }
  await expectNoSideScroll(page, "painel com erro");
  await panel.save.click();
  await expect(panel.section.getByRole("status")).toContainText("Alterações salvas");
  expect((await api.get("/legal")).terms_body).toBe("Texto próprio dos termos.");

  await panel.clear.click();
  const dialog = page.getByRole("alertdialog");
  await expect(dialog.getByRole("button", { name: "Cancelar" })).toBeFocused();
  await expectNoSideScroll(page, "confirmação da limpeza");
  await dialog.getByRole("button", { name: "Limpar" }).click();
  await expect(dialog).toBeHidden();
  await expect(panel.section.getByRole("status")).toContainText("Personalização removida");
  await expect(panel.name).toHaveValue("");
  await expect(panel.terms).toHaveValue("");
  expect(await api.get("/legal")).toMatchObject({ legal_operator_name: "", terms_body: null, has_custom_terms: false });

  await page.goto(`${SITE}/termos`);
  await expect(page.getByRole("heading", { name: "As quantidades são estimativas" })).toBeVisible();
  await expect(page.getByRole("rowheader")).toHaveText(["calcmateriais_session"]);
});
