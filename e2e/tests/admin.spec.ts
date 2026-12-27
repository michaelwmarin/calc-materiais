import { expect, expectNoSideScroll, SITE, test } from "../support/test";
import { createObra } from "../support/obra";

test("administrador remove o 2FA de outra conta e confere a Auditoria", async ({ page, account, api, request }) => {
  await account.signIn("admin");
  const target = account.email("alvo");
  expect((await account.passwordStep("alvo", request)).requires_2fa, "antes: a conta pede o código").toBe(true);

  // Deixa também uma restauração para a Auditoria mostrar
  const id = await createObra(api, "Obra da auditoria");
  const revision = await api.post(`/projects/${id}/revisions`);
  await api.post(`/projects/${id}/revisions/${revision.id}/restore`);

  await page.goto(`${SITE}/configuracoes`);
  const row = (email: string) => page.getByRole("row").filter({ hasText: email });
  const remove = page.getByRole("button", { name: `Remover 2FA de ${target}` });
  await expect(remove).toBeVisible();
  await expect(row(account.email("admin"))).toContainText("Ativo");
  await expect(row(account.email("admin")).getByRole("button", { name: /Remover 2FA/ })).toHaveCount(0);
  await expectNoSideScroll(page, "usuários");

  await test.step("remover, com um clique duplo na confirmação", async () => {
    let calls = 0;
    // Segura a resposta: os dois cliques acontecem com o pedido em andamento
    await page.route("**/2fa/disable", async (route) => {
      calls += 1;
      await new Promise((resolve) => setTimeout(resolve, 500));
      await route.continue();
    });
    await remove.click();
    const confirm = page.getByRole("alertdialog");
    await expect(confirm).toContainText("passará a entrar só com a senha");
    await expect(confirm.getByRole("button", { name: "Cancelar" })).toBeFocused();
    await expectNoSideScroll(page, "confirmação do 2FA");
    await confirm.getByRole("button", { name: "Remover 2FA" }).dblclick();
    await expect(confirm.getByRole("button", { name: "Removendo..." })).toHaveAttribute("aria-disabled", "true");
    await expect(confirm).toBeHidden();
    expect(calls, "pedidos enviados").toBe(1);
  });

  await expect(page.getByText(`2FA de ${target} removido. O próximo login pede só a senha.`)).toBeVisible();
  await expect(remove).toHaveCount(0);
  expect((await account.passwordStep("alvo", request)).requires_2fa, "depois: só a senha").toBe(false);

  await test.step("rótulos da Auditoria", async () => {
    await page.getByRole("button", { name: "Auditoria" }).click();
    for (const [event, label] of [
      ["2fa_disabled_by_admin", "2FA removido pelo administrador"],
      ["revision_restored", "Revisão restaurada"],
    ]) {
      const loaded = page.waitForResponse((r) => r.url().includes(`event_type=${event}`));
      await page.getByLabel("Evento").selectOption(event);
      await loaded;
      // Cartões no celular e no tablet, tabela no desktop. A gravação corre em segundo plano: pede de novo se atrasar
      const entry = page.locator("main li, main td").filter({ hasText: label, visible: true }).first();
      await expect(async () => {
        if (!(await entry.isVisible())) await page.getByRole("button", { name: "Atualizar" }).click();
        await expect(entry).toBeVisible({ timeout: 1_000 });
      }).toPass({ timeout: 10_000 });
      await expect(page.locator("main li, main td").filter({ hasText: event })).toHaveCount(0);
      await expectNoSideScroll(page, `auditoria: ${label}`);
    }
  });
});
