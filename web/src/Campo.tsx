import { alEnter } from "./teclado";

/** Un campo de captura: etiqueta, ayuda, unidad, rango normal y avisos, todo siempre a la vista. */
export function Campo({
  id, etiqueta, valor, onCambio, unidad, ayuda, normal, aviso, error, modo = "decimal", mayusculas, capitalizar,
  placeholder, ultimo, lista, maxLength, ref,
}: {
  id: string; etiqueta: string; valor: string; onCambio: (t: string) => void;
  unidad?: string; ayuda?: string; normal?: string; aviso?: string;
  error?: string; // lo que falla en este campo (ya solo se pasa cuando se intentó guardar)
  modo?: "texto" | "decimal" | "entero";
  mayusculas?: boolean; capitalizar?: "words"; placeholder?: string; lista?: string; maxLength?: number;
  ultimo?: boolean; // en el último campo, Enter guarda: el teclado muestra "Listo" en vez de "Siguiente"
  ref?: React.Ref<HTMLInputElement>;
}) {
  const describe = [ayuda && `${id}-ayuda`, normal && `${id}-normal`, error && `${id}-falta`, aviso && `${id}-aviso`].filter(Boolean).join(" ");
  return (
    <div className="clear-both">
      <label htmlFor={id} className="block text-sm font-medium">
        {etiqueta}
      </label>
      {ayuda && <p id={`${id}-ayuda`} className="text-xs text-suave">{ayuda}</p>}
      <div className="relative mt-1.5">
        <input
          ref={ref}
          id={id}
          name={id}
          value={valor}
          onChange={(e) => onCambio(e.target.value)}
          onKeyDown={alEnter}
          type="text"
          inputMode={modo === "texto" ? "text" : modo === "entero" ? "numeric" : "decimal"}
          autoComplete="off"
          autoCapitalize={mayusculas ? "characters" : capitalizar ?? "off"}
          enterKeyHint={ultimo ? "done" : "next"}
          placeholder={placeholder}
          list={lista}
          maxLength={maxLength}
          aria-invalid={error ? true : undefined}
          aria-describedby={describe || undefined}
          className={`campo !min-h-14 text-lg ${unidad ? "!pr-20" : ""} ${aviso ? "campo-aviso" : ""}`}
        />
        {unidad && (
          <span aria-hidden className="pointer-events-none absolute inset-y-0 right-4 flex items-center text-sm text-suave">
            {unidad}
          </span>
        )}
      </div>
      {normal && <p id={`${id}-normal`} className="mt-1 text-xs text-suave tabular">{normal}</p>}
      {error && <p id={`${id}-falta`} className="mt-1 text-sm font-medium text-rojo">{error}</p>}
      {aviso && (
        <p id={`${id}-aviso`} className="mt-1.5 border-l-2 border-ambar pl-3 text-sm">
          {aviso}
        </p>
      )}
    </div>
  );
}
