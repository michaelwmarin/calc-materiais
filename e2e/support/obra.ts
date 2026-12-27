import type { Page } from "@playwright/test";
import { expect, SITE, type Api } from "./test";

/** Obra com um muro de alvenaria e uma sala pintada, criada pela API. */
export async function createObra(api: Api, name: string): Promise<string> {
  const { id } = await api.post("/projects", { name, usage_type: "REFORMA" });
  await api.post(`/projects/${id}/rooms`, {
    name: "Muro",
    surface_type: "MURO",
    length_m: 25,
    ceiling_height_m: 1,
    masonry_config: { enabled: true },
  });
  await api.post(`/projects/${id}/rooms`, {
    name: "Sala",
    width_m: 3.5,
    length_m: 4,
    ceiling_height_m: 2.7,
    painting_config: { enabled: true },
  });
  return id;
}

export async function openObra(page: Page, id: string, query = ""): Promise<void> {
  await page.goto(`${SITE}/obras/${id}${query}`);
  await expect(page.getByRole("button", { name: "Dados e Cabeçalho" })).toBeVisible();
}

export async function openTab(page: Page, name: RegExp): Promise<void> {
  await page.locator("main").getByRole("button", { name }).click();
}

/** Cartão de um cômodo na aba "Cômodos e Cálculos". */
export function roomCard(page: Page, name: string) {
  return page.getByRole("article").filter({ has: page.getByRole("heading", { name, exact: true }) });
}

/** Salva o formulário aberto e espera ele fechar, o que só acontece se a API aceitar. */
export async function submitForm(page: Page, button: string): Promise<void> {
  const form = page.getByRole("dialog");
  await form.getByRole("button", { name: button }).click();
  await expect(form).toBeHidden();
}

/** Medidas gravadas da obra, sem as datas. */
export async function savedState(api: Api, id: string): Promise<string> {
  const { rooms, elements } = await api.get(`/projects/${id}`);
  return JSON.stringify([rooms, elements], (key, value) => (/^(created|updated)_at$/.test(key) ? undefined : value));
}
