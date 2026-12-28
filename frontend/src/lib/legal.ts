/** Endereço só se for http ou https: o servidor já valida, e a tela não depende disso para criar o link. */
export function safeHttpUrl(value: string | null | undefined): string | null {
  return value && /^https?:\/\//i.test(value) ? value : null;
}
