import type { KeyboardEvent } from "react";

/** Los campos por los que pasa Enter: cajas de texto y el botón elegido de cada grupo de opciones. */
const CAMPOS = 'input:not([disabled]), [role="radiogroup"] [role="radio"][tabindex="0"]';

/** El foco pasa al campo que sigue después del grupo de opciones `idGrupo` (o no hace nada si era el último). */
export function enfocarDespuesDe(idGrupo: string) {
  const grupo = document.getElementById(idGrupo);
  const form = grupo?.closest("form");
  if (!grupo || !form) return;
  const campos = Array.from(form.querySelectorAll<HTMLElement>(CAMPOS));
  const i = campos.findIndex((c) => grupo.contains(c));
  if (i >= 0 && i < campos.length - 1) campos[i + 1].focus();
}

/** Enter pasa al siguiente campo; en el último, guarda. Así se captura sin soltar el teclado. */
export function alEnter(e: KeyboardEvent<HTMLInputElement>) {
  // Mientras un teclado de composición (dictado, acentos, IME) arma el texto, Enter confirma esa palabra.
  if (e.key !== "Enter" || e.nativeEvent.isComposing || e.keyCode === 229) return;
  e.preventDefault();
  const form = e.currentTarget.form;
  if (!form) return;
  const campos = Array.from(form.querySelectorAll<HTMLElement>(CAMPOS));
  const i = campos.indexOf(e.currentTarget);
  if (i >= 0 && i < campos.length - 1) campos[i + 1].focus();
  else form.requestSubmit();
}
