import type { Page } from "@playwright/test";
import { expect, expectNoSideScroll, openLogin, SITE, test } from "../support/test";
import { createObra } from "../support/obra";

test("login recusa a senha errada sem perder o formulário e aceita a certa", async ({ page, account, watcher }) => {
  watcher.allow(401, "/auth/login");
  await openLogin(page, watcher);
  await expectNoSideScroll(page, "login");
  const email = page.getByLabel("E-mail");
  const password = page.getByLabel("Senha", { exact: true });
  const submit = page.getByRole("button", { name: "Entrar" });

  await email.fill(account.email("entrada"));
  await password.fill("senha-que-nao-existe");
  await submit.click();
  await expect(page.locator("form").getByRole("alert")).toHaveText("E-mail ou senha inválidos.");
  await expect(email).toHaveValue(account.email("entrada"));
  await expect(password).toHaveValue("senha-que-nao-existe");
  await expect(submit).toBeEnabled();
  expect(new URL(page.url()).pathname).toBe(`${SITE}/login`);

  await password.fill(account.password);
  await submit.click();
  await page.waitForURL(`**${SITE}/obras`);
  await expect(page.getByRole("button", { name: "Nova obra" })).toBeVisible();
});

test("páginas cabem na largura da tela e o botão Sair funciona", async ({ page, account, api, watcher, viewport }) => {
  // Administrador: o menu com mais itens
  await account.signIn("sair");
  const id = await createObra(api, "Obra com um nome comprido para ocupar a largura do cabeçalho");
  const pages: [string, string | RegExp][] = [
    ["/obras", "Minhas Obras"],
    ["/conta", "Minha conta"],
    ["/configuracoes", "Configurações"],
    [`/obras/${id}`, /^Obra com um nome comprido/],
    [`/obras/${id}/comparar`, "Comparar cenários"],
    [`/obras/${id}/revisoes`, "Revisões"],
  ];
  const wide = (viewport?.width ?? 0) >= 768;
  const logout = page.locator("header").getByRole("button", { name: "Sair" });

  for (const [path, heading] of pages) {
    await page.goto(SITE + path);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    await expectNoSideScroll(page, path);
    if (!wide) continue;
    const box = await logout.boundingBox();
    expect(box, `${path}: botão Sair`).not.toBeNull();
    expect(box!.x, `${path}: Sair, à esquerda`).toBeGreaterThanOrEqual(0);
    expect(box!.x + box!.width, `${path}: Sair, à direita`).toBeLessThanOrEqual(viewport!.width);
  }

  if (!wide) await page.getByRole("button", { name: "Abrir menu" }).click();
  // Sem sessão, /obras ainda consulta a API antes de voltar ao login
  for (const path of ["/auth/me", "/projects", "/templates"]) watcher.allow(401, path);
  // O Playwright só clica se o centro do botão estiver livre
  await logout.click();
  await expectLoginPage(page);
  await page.goto(`${SITE}/obras`);
  await expectLoginPage(page);
});

/** Sem waitForURL: ao sair, a página pede /login duas vezes seguidas, e a primeira navegação é cancelada. */
async function expectLoginPage(page: Page): Promise<void> {
  await expect(page).toHaveURL(new RegExp(`${SITE}/login$`));
  await expect(page.getByRole("heading", { name: "Entrar na conta" })).toBeVisible();
}
