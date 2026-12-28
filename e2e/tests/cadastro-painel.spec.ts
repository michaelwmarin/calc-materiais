import type { Page } from "@playwright/test";
import { API, expect, expectNoSideScroll, openLogin, SITE, test, watchOutside } from "../support/test";

// O cadastro público é de todo o site: este arquivo roda depois dos outros, uma tela por vez (playwright.config.ts)

const PATH = "/settings/registration";

test.afterEach(async ({ account, api }) => {
  await account.signIn("sair");
  await api.put(PATH, { public_registration_enabled: null });
});

async function openCard(page: Page) {
  await page.goto(`${SITE}/configuracoes`);
  const card = page.getByRole("region", { name: "Cadastro público" });
  await expect(card.getByText("Desligado", { exact: true })).toBeVisible();
  return {
    card,
    dialog: page.getByRole("alertdialog"),
    on: card.getByRole("button", { name: "Ligar cadastro" }),
    off: card.getByRole("button", { name: "Desligar cadastro" }),
    reset: card.getByRole("button", { name: /^Usar o padrão do servidor/ }),
  };
}

test("administrador liga o cadastro, uma pessoa cria a conta e ele desliga de novo", async ({
  page, context, account, api, watcher, viewport,
}, info) => {
  const outside = watchOutside(page);
  const link = page.getByRole("link", { name: "Criar conta" });

  await openLogin(page, watcher);
  await expect(link, "desligado por padrão").toHaveCount(0);

  await account.signIn("sair");
  const { card, dialog, on, off, reset } = await openCard(page);
  await expect(card).toContainText("Vale o padrão do servidor (.env).");
  await expect(reset).toHaveCount(0);
  for (const tab of [/^Usuários/, /^SMTP/, /^Termos/, "Auditoria"]) {
    await expect(page.getByRole("button", { name: tab })).toBeVisible();
  }
  await expectNoSideScroll(page, "cartão desligado");
  if (viewport!.width >= 768) {
    const box = await page.locator("header").getByRole("button", { name: "Sair" }).boundingBox();
    expect(box!.x, "Sair, à esquerda").toBeGreaterThanOrEqual(0);
    expect(box!.x + box!.width, "Sair, à direita").toBeLessThanOrEqual(viewport!.width);
  }

  await test.step("o diálogo avisa os riscos, e cancelar não liga", async () => {
    await on.click();
    await expect(dialog).toContainText("não confirma o e-mail");
    await expect(dialog).toContainText("Termos e Privacidade");
    await expect(dialog).toContainText("2FA");
    await expectNoSideScroll(page, "diálogo");
    await dialog.getByRole("button", { name: "Cancelar" }).click();
    await expect(dialog).toBeHidden();
    expect(await api.get(PATH)).toMatchObject({ effective: false, saved: null });
  });

  await test.step("ligar, com um clique duplo", async () => {
    let calls = 0;
    await page.route(`**${API}${PATH}`, async (route) => {
      if (route.request().method() === "PUT") calls += 1;
      await new Promise((resolve) => setTimeout(resolve, 300));
      await route.continue();
    });
    await on.click();
    await dialog.getByRole("button", { name: "Ligar cadastro" }).dblclick();
    await expect(card.getByRole("status")).toContainText("Cadastro ligado");
    expect(calls, "pedidos enviados").toBe(1);
    await page.unroute(`**${API}${PATH}`);
    await expect(card.getByText("Ligado", { exact: true })).toBeVisible();
    await expect(card).toContainText("Definido neste painel");
    await expect(reset).toHaveText("Usar o padrão do servidor (desligado)");
    await expectNoSideScroll(page, "cartão ligado");
  });

  await test.step("sair leva ao login já com o link, sem recarregar a página", async () => {
    if (viewport!.width < 768) await page.getByRole("button", { name: "Abrir menu" }).click();
    await page.locator("header").getByRole("button", { name: "Sair" }).click();
    await expect(page).toHaveURL(new RegExp(`${SITE}/login$`));
    await expect(link).toBeVisible();
    await expectNoSideScroll(page, "login com o link");
  });

  await test.step("a pessoa cria a conta, com o aceite dos termos", async () => {
    await link.click();
    await page.getByLabel("Nome completo").fill("Pessoa Exemplo");
    await page.getByLabel("E-mail").fill(`cadastro-${info.project.name}@example.com`);
    await page.getByLabel("Senha", { exact: true }).fill(account.password);
    await page.getByLabel("Confirmar senha").fill(account.password);
    const submit = page.getByRole("button", { name: "Criar conta" });
    await expect(submit).toBeDisabled();
    await page.getByRole("checkbox", { name: /^Li e concordo/ }).check();
    await submit.click();
    await expect(page.getByRole("button", { name: "Nova obra" })).toBeVisible();
    expect((await api.get("/auth/me")).role).toBe("user");
  });

  await test.step("desligar vale na hora", async () => {
    await account.signIn("sair");
    await page.goto(`${SITE}/configuracoes`);
    await off.click();
    await expect(dialog).toHaveCount(0);
    await expect(card.getByRole("status")).toContainText("Cadastro desligado");
    await expect(card.getByText("Desligado", { exact: true })).toBeVisible();
    const refused = await page.request.post(`${API}/auth/register`, { data: {} });
    expect(refused.status(), "cadastro pela API").toBe(403);
    await context.clearCookies();
    await openLogin(page, watcher);
    await expect(link).toHaveCount(0);
    await page.goto(`${SITE}/cadastro`);
    await expect(page.getByLabel("Nome completo")).toHaveCount(0);
  });

  await test.step("voltar ao padrão do servidor", async () => {
    await account.signIn("sair");
    await page.goto(`${SITE}/configuracoes`);
    await reset.click();
    await expect(card).toContainText("Vale o padrão do servidor (.env).");
    await expect(reset).toHaveCount(0);
    expect(await api.get(PATH)).toMatchObject({ effective: false, saved: null });
  });

  await test.step("rótulo da Auditoria", async () => {
    await page.getByRole("button", { name: "Auditoria" }).click();
    const loaded = page.waitForResponse((r) => r.url().includes("event_type=instance_settings_updated"));
    await page.getByLabel("Evento").selectOption({ label: "Cadastro público ligado ou desligado" });
    await loaded;
    const entry = page
      .locator("main li, main tr")
      .filter({ hasText: "Cadastro público ligado ou desligado", visible: true })
      .filter({ hasText: "cadastro público: ligado · definido por: painel" })
      .first();
    await expect(async () => {
      if (!(await entry.isVisible())) await page.getByRole("button", { name: "Atualizar" }).click();
      await expect(entry).toBeVisible({ timeout: 1_000 });
    }).toPass({ timeout: 10_000 });
    await expectNoSideScroll(page, "auditoria");
  });
  expect(outside, "pedidos a outros sites").toEqual([]);
});

test("erros mantêm a situação mostrada, e abrir pelo padrão do servidor também avisa", async ({
  page, account, api, watcher,
}) => {
  await account.signIn("sair");
  const { card, dialog, on, off, reset } = await openCard(page);
  const failures = [
    [403, "Origem da requisição não autorizada."],
    [429, "Aguarde um minuto"],
    [500, "Não foi possível alterar o cadastro."],
  ] as const;
  const answer = (status: number, json: unknown) =>
    page.route(`**${API}${PATH}`, (route) => route.fulfill({ status, json }));

  await on.click();
  for (const [status, message] of failures) {
    watcher.allow(status, PATH);
    await answer(status, { detail: message });
    await dialog.getByRole("button", { name: "Ligar cadastro" }).click();
    await expect(dialog.getByRole("alert"), String(status)).toContainText(message);
    await page.unroute(`**${API}${PATH}`);
  }
  await expectNoSideScroll(page, "diálogo com erro");
  await expect(card.getByText("Desligado", { exact: true })).toBeVisible();
  // O mesmo diálogo conclui quando o servidor volta
  await dialog.getByRole("button", { name: "Ligar cadastro" }).click();
  await expect(dialog).toBeHidden();
  await expect(card.getByText("Ligado", { exact: true })).toBeVisible();

  await answer(500, { detail: "falha" });
  await off.click();
  await expect(card.getByRole("alert")).toContainText("Não foi possível alterar o cadastro.");
  await expect(card.getByText("Ligado", { exact: true })).toBeVisible();
  await expectNoSideScroll(page, "cartão com erro");
  expect((await api.get(PATH)).effective).toBe(true);

  // Falha ao carregar, com nova tentativa
  await page.reload();
  await expect(card.getByRole("alert")).toContainText("Não foi possível consultar o cadastro público.");
  await expect(on).toHaveCount(0);
  await page.unroute(`**${API}${PATH}`);

  // Servidor com o cadastro ligado no .env e desligado pelo painel
  await answer(200, { effective: false, saved: false, server_default: true, updated_at: "2031-05-06T12:00:00Z" });
  await card.getByRole("button", { name: "Tentar de novo" }).click();
  await expect(card.getByRole("alert")).toHaveCount(0);
  await expect(reset).toHaveText("Usar o padrão do servidor (ligado)");
  await expectNoSideScroll(page, "cartão com o padrão ligado");
  await reset.click();
  await expect(dialog).toContainText("não confirma o e-mail");
  await dialog.getByRole("button", { name: "Cancelar" }).click();
  await page.unroute(`**${API}${PATH}`);
});
