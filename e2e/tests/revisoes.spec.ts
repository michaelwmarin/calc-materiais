import { expect, expectNoSideScroll, SITE, test } from "../support/test";
import { createObra, openObra, openTab, roomCard, savedState, submitForm } from "../support/obra";

test("restaurar uma revisão, conferir Compras e exportar", async ({ page, account, api }) => {
  await account.signIn("obra");
  const id = await createObra(api, "Obra das revisões");
  await api.post(`/projects/${id}/elements`, { element_type: "CONCRETO", name: "Sapatas", config: { quantity: 4 } });
  const original = await savedState(api, id);
  const revisions = `${SITE}/obras/${id}/revisoes`;
  const form = page.getByRole("dialog");
  const confirm = page.getByRole("alertdialog");

  await test.step("salvar a Rev. 1", async () => {
    await page.goto(revisions);
    await page.getByLabel("Observação (opcional)").fill("Medidas conferidas");
    await page.getByRole("button", { name: "Salvar revisão" }).click();
    await expect(page.getByRole("button", { name: "Restaurar a Rev. 1" })).toBeVisible();
  });

  await test.step("editar, excluir e adicionar", async () => {
    await openObra(page, id);
    await roomCard(page, "Sala").getByRole("button", { name: "Editar" }).click();
    await form.getByLabel("Largura (m)").fill("7");
    await submitForm(page, "Salvar cômodo");

    await page.getByRole("button", { name: "Excluir Muro" }).click();
    await expect(confirm).toContainText('Excluir "Muro" desta obra?');
    await confirm.getByRole("button", { name: "Excluir" }).click();
    await expect(confirm).toBeHidden();
    await expect(roomCard(page, "Muro")).toHaveCount(0);

    await page.getByRole("button", { name: "Novo cômodo" }).click();
    await form.getByLabel("Nome do cômodo / superfície *").fill("Varanda");
    await submitForm(page, "Adicionar cômodo");
    await expect(roomCard(page, "Varanda")).toBeVisible();
  });

  await test.step("iniciar as compras com a obra alterada", async () => {
    await openTab(page, /^Compras/);
    await page.getByRole("button", { name: "Iniciar compras" }).click();
    await expect(page.getByRole("region", { name: "Resumo das compras" })).toBeVisible();
    await expect(page.getByText("O cálculo atual mudou")).toHaveCount(0);
  });
  const budget = (await api.get(`/projects/${id}/purchases`)).items;
  const changed = await savedState(api, id);

  await test.step("restaurar a Rev. 1 pelo diálogo próprio", async () => {
    await page.goto(revisions);
    await page.getByRole("button", { name: "Restaurar a Rev. 1" }).click();
    await expect(confirm).toContainText("O estado atual é salvo antes, em uma revisão automática (1 / 25 em uso).");
    await expectNoSideScroll(page, "confirmação da restauração");
    expect(await savedState(api, id), "nada muda antes de confirmar").toBe(changed);
    await confirm.getByRole("button", { name: "Confirmar restauração" }).click();
    await expect(confirm).toBeHidden();

    const notice = page.getByRole("status");
    await expect(notice).toContainText("Rev. 1 restaurada.");
    await expect(notice).toContainText("O estado anterior foi salvo como Rev. 2.");
    await expect(page.getByRole("button", { name: "Restaurar a Rev. 2" })).toBeVisible();
    await expectNoSideScroll(page, "aviso da restauração");
  });

  await test.step("a obra volta à Rev. 1, sem divergência", async () => {
    // Um cômodo recriado ganha outro id
    const withoutIds = (state: string) => state.replace(/"id":"[^"]+",?/g, "");
    expect(withoutIds(await savedState(api, id))).toBe(withoutIds(original));
    const { revisions: saved } = await api.get(`/projects/${id}/revisions`);
    const first = saved.find((r: { revision_number: number }) => r.revision_number === 1);
    const diff = await api.get(`/projects/${id}/revisions/${first.id}/compare?against=current`);
    expect(diff.rooms).toEqual([]);
    expect(diff.elements).toEqual([]);
    expect(diff.materials.rows.length).toBeGreaterThan(0);
    expect(diff.materials.rows.filter((row: { difference: number }) => row.difference !== 0)).toEqual([]);
  });

  await test.step("Conferir Compras avisa a divergência e não mexe no orçado", async () => {
    // Regressão: em navegadores novos scrollIntoView devolve uma Promise, e o aviso quebrava ao sair da página
    await page.getByRole("link", { name: "Conferir Compras" }).click();
    await page.waitForURL(/\?aba=compras$/);
    await expect(page.getByText("O cálculo atual mudou em")).toBeVisible();
    await expectNoSideScroll(page, "Compras");
    expect((await api.get(`/projects/${id}/purchases`)).items).toEqual(budget);

    await page.getByRole("button", { name: "Atualizar orçado" }).click();
    await confirm.getByRole("button", { name: "Atualizar orçado" }).click();
    await expect(confirm).toBeHidden();
    await expect(page.getByText("O cálculo atual mudou em")).toHaveCount(0);
  });

  await test.step("CSV com 6 colunas e PDF", async () => {
    await openTab(page, /^Lista de Compras/);
    const responseOf = async (name: string) => {
      const link = page.getByRole("link", { name });
      const [download] = await Promise.all([page.waitForEvent("download"), link.click()]);
      expect(download.suggestedFilename()).toMatch(/^calcmateriais-obra-das-revis.*\.(csv|pdf)$/);
      return page.request.get((await link.getAttribute("href"))!);
    };

    const csv = await responseOf("Exportar CSV");
    expect(csv.status()).toBe(200);
    const rows = (await csv.text()).split(/\r?\n/).map((line) => line.split(";"));
    const header = rows.findIndex(([first]) => first === "Categoria");
    const table = rows.slice(header, rows.findIndex((row, i) => i > header && row.length === 1));
    const { items } = await api.get(`/projects/${id}/shopping-list`);
    expect(table).toHaveLength(items.length + 1);
    expect(new Set(table.map((row) => row.length)), "colunas do CSV").toEqual(new Set([6]));

    const pdf = await responseOf("Exportar PDF Técnico");
    expect(pdf.status()).toBe(200);
    expect(pdf.headers()["content-type"]).toBe("application/pdf");
    expect((await pdf.body()).subarray(0, 5).toString()).toBe("%PDF-");
  });
});
