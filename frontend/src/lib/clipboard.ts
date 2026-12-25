/** Copia texto; devolve `false` se o navegador bloquear todas as formas de copiar. */
export async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Permissão negada ou navegador embutido: tenta a forma antiga abaixo
  }

  const previousFocus = document.activeElement;
  const area = document.createElement("textarea");
  area.value = text;
  area.readOnly = true; // evita abrir o teclado no celular
  area.style.position = "fixed";
  area.style.top = "0";
  area.style.opacity = "0";
  area.style.fontSize = "16px"; // abaixo disso o iOS aplica zoom ao focar
  document.body.appendChild(area);
  try {
    area.focus({ preventScroll: true });
    area.setSelectionRange(0, text.length);
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    area.remove();
    if (previousFocus instanceof HTMLElement) {
      previousFocus.focus({ preventScroll: true });
    }
  }
}
