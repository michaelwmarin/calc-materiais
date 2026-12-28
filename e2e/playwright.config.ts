import { defineConfig } from "@playwright/test";

const LOCALE = { locale: "pt-BR", timezoneId: "America/Sao_Paulo" };

/** Os nomes também identificam as contas criadas pelo seed.py. */
const SCREENS = [
  { name: "celular", use: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  { name: "tablet", use: { viewport: { width: 768, height: 1024 } } },
  { name: "desktop", use: { viewport: { width: 1280, height: 900 } } },
];
const SHARED = "**/*-painel.spec.ts";

export default defineConfig({
  testDir: "./tests",
  outputDir: "./test-results",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  workers: Number(process.env.E2E_WORKERS || 3),
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"]],
  use: {
    ...LOCALE,
    baseURL: "http://localhost:8081",
    actionTimeout: 10_000,
    navigationTimeout: 20_000,
    permissions: ["clipboard-read", "clipboard-write"],
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    launchOptions: { executablePath: process.env.CHROMIUM_PATH || undefined },
  },
  projects: [
    ...SCREENS.map(({ name, use }) => ({ name, use, testIgnore: SHARED })),
    // Alteram os textos legais e o cadastro público, que são de todo o site: rodam depois dos outros testes e uma tela por vez
    ...SCREENS.map(({ name, use }, index) => ({
      name: `painel-${name}`,
      use,
      testMatch: SHARED,
      // Também dentro do arquivo: um teste apagaria o texto do outro
      fullyParallel: false,
      dependencies: index === 0 ? SCREENS.map((screen) => screen.name) : [`painel-${SCREENS[index - 1].name}`],
    })),
  ],
});
