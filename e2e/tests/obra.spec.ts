import { expect, expectNoSideScroll, SITE, test } from "../support/test";
import { openObra, openTab, roomCard, submitForm } from "../support/obra";

test("obra com drywall e concreto: cadastro, lista, memória e WhatsApp", async ({ page, account, api }) => {
  await account.signIn("obra");
  await page.goto(`${SITE}/obras`);
  await page.getByRole("button", { name: "Nova obra" }).click();
  await page.getByLabel("Nome da obra *").fill("Obra pela tela");
  await page.getByRole("dialog").getByRole("button", { name: "Criar obra" }).click();
  await page.waitForURL(/\/obras\/[0-9a-f-]{36}$/);
  const id = new URL(page.url()).pathname.split("/").pop()!;
  const form = page.getByRole("dialog");

  await test.step("muro com parede de drywall", async () => {
    await page.getByRole("button", { name: "Novo cômodo" }).click();
    await form.getByLabel("Nome do cômodo / superfície *").fill("Muro");
    await form.getByLabel("Tipo de geometria").selectOption("MURO");
    await form.getByLabel("Extensão (m)").fill("25");
    await form.getByLabel("Altura (m)").fill("1");
    await form.getByLabel("Desconto de vãos (m²)").fill("0");
    await form.getByRole("checkbox", { name: "H. Parede de Drywall" }).check();
    await form.getByLabel("Montantes a cada (cm)").fill("40");
    await form.getByLabel("Chapas por face").selectOption("2");
    await expectNoSideScroll(page, "formulário da parede de drywall");
    await submitForm(page, "Adicionar cômodo");
  });

  await test.step("sala com piso, forro e acessórios", async () => {
    await page.getByRole("button", { name: "Novo cômodo" }).click();
    await form.getByLabel("Nome do cômodo / superfície *").fill("Sala");
    await form.getByRole("checkbox", { name: /^C\. / }).check();
    await form.getByRole("checkbox", { name: "G. Forro de Drywall" }).check();
    for (const name of [/^União F530/, "Parafuso metal-metal", /^Bucha ou pino/, "Lã termoacústica"]) {
      await form.getByRole("checkbox", { name }).check();
    }
    await expectNoSideScroll(page, "formulário do forro");
    await submitForm(page, "Adicionar cômodo");
  });

  await test.step("elemento de concreto com inchamento e identificação", async () => {
    await openTab(page, /^Fora dos Cômodos/);
    await page.getByRole("button", { name: "Concreto", exact: true }).click();
    await form.getByLabel("Nome", { exact: true }).fill("Vergas das janelas");
    await form.getByLabel("Formato").selectOption("VIGA");
    await form.getByLabel("Identificação (opcional)").selectOption("VERGA");
    await form.getByLabel("Inchamento da areia (%)").fill("25");
    await expectNoSideScroll(page, "formulário do concreto");
    await submitForm(page, "Adicionar elemento");
  });

  await test.step("tudo continua lá depois de recarregar", async () => {
    await openObra(page, id);
    await expect(roomCard(page, "Muro")).toContainText("2 chapas por face · montantes a cada 40 cm");
    const sala = roomCard(page, "Sala");
    for (const text of ["União F530:", "Metal-metal:", "Bucha ou pino:", "Lã:"]) await expect(sala).toContainText(text);
    await expectNoSideScroll(page, "cartões dos cômodos");

    await roomCard(page, "Muro").getByRole("button", { name: "Editar" }).click();
    await expect(form.getByLabel("Montantes a cada (cm)")).toHaveValue("40");
    await expect(form.getByLabel("Chapas por face")).toHaveValue("2");
    await form.getByRole("button", { name: "Cancelar" }).click();

    await openTab(page, /^Fora dos Cômodos/);
    await expect(page.locator("main")).toContainText("Verga ou contraverga · Viga ou baldrame");
    const { elements } = await api.get(`/projects/${id}`);
    expect(elements[0].config).toMatchObject({ purpose: "VERGA", sand_bulking_pct: 25 });
  });

  await test.step("lista: etapa, memória de cálculo e texto do WhatsApp", async () => {
    await openTab(page, /^Lista de Compras/);
    await page.getByRole("button", { name: "Copiar para WhatsApp" }).click();
    await expect(page.getByRole("button", { name: "Copiado!" })).toBeVisible();
    const lines = (await page.evaluate(() => navigator.clipboard.readText())).split("\n");
    expect(lines).toContain("*Forro e Drywall*");
    // Lata fechada: o consumo é menor que a embalagem. Rejunte: os pacotes somam o total
    expect(lines.find((line) => line.startsWith("- Tinta"))).toMatch(/\(consumo: [\d.,]+ L\)$/);
    expect(lines.find((line) => line.startsWith("- Rejunte"))).toMatch(/\(total: [\d.,]+ kg\)$/);
    expect(lines.find((line) => line.startsWith("- Montante"))).toMatch(/: \d+ barras de 3,00 m$/);

    const stages = page.getByRole("group", { name: "Filtrar por etapa da obra" });
    await stages.getByRole("button", { name: /^Concreto e Estrutura/ }).click();
    // A mesma lista existe em cartões e em tabela: só um dos dois aparece em cada largura
    await page.getByRole("button", { name: /^Ver cálculo: Areia/ }).filter({ visible: true }).click();
    await expect(page.getByText(/× 1,25 de inchamento/).filter({ visible: true })).toBeVisible();

    await stages.getByRole("button", { name: /^Forro e Drywall/ }).click();
    await page.getByRole("button", { name: /^Ver cálculo: Montante/ }).filter({ visible: true }).click();
    await expect(page.getByText(/montantes × 1,00 m/).filter({ visible: true })).toBeVisible();
    await expectNoSideScroll(page, "lista com a memória aberta");

    const list = await api.get(`/projects/${id}/shopping-list?stage=FORRO_DRYWALL`);
    const keys = list.items.map((item: { item_key: string }) => item.item_key).join(" ");
    for (const key of ["drywall-stud:", "drywall-joiner", "drywall-anchor", "drywall-insulation:"]) {
      expect(keys).toContain(key);
    }
  });
});
