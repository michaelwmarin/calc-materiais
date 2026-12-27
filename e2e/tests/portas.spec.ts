import { expect, expectNoSideScroll, test } from "../support/test";
import { createObra, openObra, roomCard, submitForm } from "../support/obra";

test("portas: correr, duas folhas e direção da abertura, da tela à prévia", async ({ page, account, api }) => {
  await account.signIn("obra");
  const id = await createObra(api, "Obra com portas");
  await openObra(page, id);
  await roomCard(page, "Sala").getByRole("button", { name: "Editar" }).click();
  const form = page.getByRole("dialog");
  const drawing = form.getByRole("img", { name: /^Planta baixa esquemática/ });
  const leaves = drawing.locator("[data-leaf]");
  const type = form.getByLabel("Tipo de porta");
  await form.getByRole("button", { name: "Porta", exact: true }).click();
  await form.getByLabel("Parede (opcional)").selectOption("DIREITA");
  await form.getByLabel("Distância (m)").fill("1.5");

  await test.step("de abrir: lado e sentido mudam o desenho", async () => {
    await expect(type).toHaveValue("ABRIR");
    await expect(leaves).toHaveCount(1);
    const seen = new Set<string | null>();
    for (const side of ["Cima", "Baixo"]) {
      await form.getByLabel("Dobradiças").selectOption({ label: side });
      for (const swing of ["Dentro", "Fora"]) {
        await form.getByLabel("Abre para").selectOption({ label: swing });
        seen.add(await leaves.first().getAttribute("d"));
      }
    }
    expect(seen.size, "quatro aberturas diferentes").toBe(4);
  });

  await test.step("de abrir com 2 folhas: sem lado", async () => {
    await type.selectOption("ABRIR_DUPLA");
    await expect(leaves).toHaveCount(2);
    await expect(form.getByLabel("Dobradiças")).toHaveCount(0);
  });

  await test.step("de correr: uma folha ao lado da parede ou duas dentro do vão", async () => {
    await type.selectOption("CORRER");
    await expect(leaves).toHaveCount(3);
    await form.getByLabel("Corre para").selectOption({ label: "Baixo" });
    await form.getByLabel("Largura (m)").last().fill("1.6");
    await expect(leaves).toHaveCount(4);
    await expect(form.getByLabel("Corre para")).toHaveCount(0);
    await form.getByLabel("Largura (m)").last().fill("0.9");
    await expect(form.getByLabel("Corre para")).toHaveValue("FIM");
  });

  await expectNoSideScroll(page, "formulário com portas");
  await submitForm(page, "Salvar cômodo");
  await openObra(page, id);
  const { rooms } = await api.get(`/projects/${id}`);
  const [door] = rooms.find((room: { name: string }) => room.name === "Sala").extras_config.openings;
  expect([door.door_type, door.door_side, door.door_swing]).toEqual(["CORRER", "FIM", "FORA"]);
  await roomCard(page, "Sala").getByRole("button", { name: "Prévia 2D" }).click();
  await expect(roomCard(page, "Sala").locator("[data-leaf]")).toHaveCount(3);
  await expectNoSideScroll(page, "prévia com porta de correr");
});
