import { API, expect, expectNoSideScroll, SITE, test } from "../support/test";
import { createObra, savedState } from "../support/obra";

test("comparativo com drywall não altera a obra", async ({ page, account, api }) => {
  await account.signIn("obra");
  const id = await createObra(api, "Obra do comparativo");
  const before = await savedState(api, id);
  const writes: string[] = [];
  page.on("request", (request) => {
    if (request.method() !== "GET") writes.push(`${request.method()} ${new URL(request.url()).pathname}`);
  });

  await page.goto(`${SITE}/obras/${id}/comparar`);
  await page.getByLabel("Cômodo de partida").selectOption({ label: "Muro" });
  const result = page.getByRole("region", { name: "Resultado da comparação" });
  for (const preset of ["Alvenaria × drywall", "Drywall (60 × 40 cm)"]) {
    await page.getByRole("button", { name: preset }).click();
    const response = page.waitForResponse((r) => r.url().endsWith("/compare"));
    await page.getByRole("button", { name: "Comparar", exact: true }).click();
    expect((await response).status(), preset).toBe(200);
    await expect(result).toContainText("Montante");
    await expect(result).toContainText(preset.startsWith("Alvenaria") ? "Bloco" : "Drywall 40 cm");
    await expect(result).not.toContainText("mudaram depois");
    await expectNoSideScroll(page, preset);
  }

  expect(new Set(writes), "só a rota de comparação").toEqual(new Set([`POST ${API}/projects/${id}/compare`]));
  expect(await savedState(api, id), "obra gravada").toBe(before);
});
