import { createHmac } from "node:crypto";
import { expect, test as base, type APIRequestContext, type APIResponse, type Page } from "@playwright/test";

export const SITE = "/materiais";
export const API = `${SITE}/api`;
const PASSWORD = process.env.E2E_PASSWORD ?? "";

type Role = "admin" | "sair" | "alvo" | "entrada" | "obra";

/** Código do aplicativo autenticador (RFC 6238), para as contas com 2FA. */
function totpCode(): string {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...(process.env.E2E_TOTP_SECRET ?? "")]
    .map((char) => alphabet.indexOf(char).toString(2).padStart(5, "0"))
    .join("");
  const key = Buffer.from((bits.match(/.{8}/g) ?? []).map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const digest = createHmac("sha1", key).update(counter).digest();
  const offset = digest[19] & 15;
  return String((digest.readUInt32BE(offset) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

/** Conta desta tela para um papel do seed.py. */
export class Account {
  constructor(
    private page: Page,
    private screen: string,
  ) {}

  email(role: Role): string {
    return `${role}-${this.screen}@example.com`;
  }

  get password(): string {
    return PASSWORD;
  }

  /** Primeira etapa do login. Com o `request` do teste, no lugar do da página, a sessão aberta não muda. */
  async passwordStep(
    role: Role,
    request: APIRequestContext = this.page.request,
  ): Promise<{ requires_2fa: boolean; temp_token?: string }> {
    const response = await request.post(`${API}/auth/login`, {
      data: { email: this.email(role), password: PASSWORD },
    });
    expect(response.status(), "login com a senha").toBe(200);
    return response.json();
  }

  /** Entra pela API: o formulário de login tem teste próprio. */
  async signIn(role: Role): Promise<void> {
    const { requires_2fa, temp_token } = await this.passwordStep(role);
    if (!requires_2fa) return;
    const response = await this.page.request.post(`${API}/auth/verify-2fa`, {
      data: { temp_token, code: totpCode() },
    });
    expect(response.status(), "código do 2FA").toBe(200);
  }
}

/** API com a sessão da página, para preparar dados e conferir o que foi gravado. */
export class Api {
  constructor(private page: Page) {}

  private async json(response: APIResponse, what: string) {
    expect(response.ok(), `${what}: ${response.status()}`).toBe(true);
    return response.json();
  }

  async get(path: string) {
    return this.json(await this.page.request.get(API + path), `GET ${path}`);
  }

  async put(path: string, data: unknown) {
    return this.json(await this.page.request.put(API + path, { data }), `PUT ${path}`);
  }

  async post(path: string, data: unknown = {}) {
    return this.json(await this.page.request.post(API + path, { data }), `POST ${path}`);
  }
}

/** Guarda erros do console, exceções e diálogos nativos; o teste falha se sobrar algum que ele não previu. */
export class Watcher {
  private problems: string[] = [];
  private expected: { status: number; url: string }[] = [];

  constructor(page: Page) {
    page.on("pageerror", (error) => this.problems.push(`exceção: ${error.stack ?? error.message}`));
    page.on("dialog", (dialog) => {
      this.problems.push(`diálogo nativo (${dialog.type()}): ${dialog.message()}`);
      void dialog.dismiss();
    });
    page.on("console", (message) => {
      if (message.type() !== "error") return;
      const url = message.location().url;
      const isExpected = this.expected.some(
        (e) => url.endsWith(e.url) && message.text().includes(`status of ${e.status}`),
      );
      if (!isExpected) this.problems.push(`console: ${message.text()} [${url}]`);
    });
  }

  /** O navegador registra no console toda resposta de erro: libera só a que o teste provoca. */
  allow(status: number, path: string): void {
    this.expected.push({ status, url: API + path });
  }

  check(): void {
    expect(this.problems, "console, exceções e diálogos nativos").toEqual([]);
  }
}

/** Endereços pedidos pela página fora do próprio site. */
export function watchOutside(page: Page): string[] {
  const outside: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.protocol.startsWith("http") && url.hostname !== "localhost") outside.push(request.url());
  });
  return outside;
}

interface Fixtures {
  account: Account;
  api: Api;
  watcher: Watcher;
}

export const test = base.extend<Fixtures>({
  account: async ({ page }, use, info) => use(new Account(page, info.project.name.replace("termos-", ""))),
  api: async ({ page }, use) => use(new Api(page)),
  // auto: vale para todos os testes, mesmo os que não a citam
  watcher: [
    async ({ page }, use) => {
      const watcher = new Watcher(page);
      await use(watcher);
      watcher.check();
    },
    { auto: true },
  ],
});

export { expect };

/** Nada na página passa da largura da tela. */
export async function expectNoSideScroll(page: Page, where: string): Promise<void> {
  const { scrollWidth, clientWidth } = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(scrollWidth, `${where}: scrollWidth ${scrollWidth} <= clientWidth ${clientWidth}`).toBeLessThanOrEqual(
    clientWidth,
  );
}

/** Abre a tela de login já interativa: antes disso, o React descartaria o que fosse digitado. */
export async function openLogin(page: Page, watcher: Watcher, site = SITE): Promise<void> {
  watcher.allow(401, "/auth/me"); // sem sessão, é a resposta normal
  await Promise.all([
    page.waitForResponse((response) => response.url().endsWith("/api/auth/me")),
    page.waitForResponse((response) => response.url().endsWith("/api/auth/config")),
    page.goto(`${site}/login`),
  ]);
  await expect(page.getByRole("heading", { name: "Entrar na conta" })).toBeVisible();
}
