import { useEffect, useMemo, useRef, useState } from "react";
import { Campo } from "../Campo";
import { api, ErrorApi } from "../api";
import { guardarPendienteCata, nuevoId } from "../offline";
import type { Pendiente } from "../offline";
import { enfocarDespuesDe } from "../teclado";
import type { Catalogos, CataPayload, LoteResumen } from "../tipos";
import { Boton, ErrorCaja, GrupoOpciones } from "../ui";

const UNO_A_CINCO = [1, 2, 3, 4, 5].map((n) => ({ valor: n, texto: String(n) }));
const CERO_A_DIEZ = Array.from({ length: 11 }, (_, n) => ({ valor: n, texto: String(n) }));

/**
 * "Registrar cata": el lote (por nombre o por código de trazabilidad), nueve atributos de 1 a 5
 * en botones grandes y una calificación global de 0 a 10. Funciona sin conexión: queda en el teléfono.
 */
export function RegistrarCata({
  catalogos, nombre, codigoInicial, onCancelar, onPendiente,
}: {
  catalogos: Catalogos;
  nombre: string;
  codigoInicial?: string;
  onCancelar: () => void;
  onPendiente: (p: Pendiente) => void;
}) {
  const [codigo, setCodigo] = useState(codigoInicial ?? "");
  const [valores, setValores] = useState<Record<string, number | null>>({});
  const [global, setGlobal] = useState<number | null>(null);
  const [notas, setNotas] = useState("");
  const [intento, setIntento] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [guardada, setGuardada] = useState<{ codigo: string; trazabilidad: string } | null>(null);
  const [lotes, setLotes] = useState<LoteResumen[]>([]);
  const primerCampo = useRef<HTMLInputElement>(null);
  const atributos = catalogos.atributos_cata;

  // Los lotes recientes se sugieren al escribir (si no hay red, se escribe el código a mano).
  useEffect(() => {
    api.lotes({ orden: "fecha" }).then(setLotes).catch(() => undefined);
  }, []);
  useEffect(() => {
    if (!guardada) primerCampo.current?.focus();
  }, [guardada]);

  const falta = useMemo(() => {
    const f: string[] = [];
    if (codigo.trim() === "") f.push("codigo");
    for (const a of atributos) if (valores[a.clave] == null) f.push(a.clave);
    if (global === null) f.push("global");
    return f;
  }, [codigo, valores, global, atributos]);
  const marca = (id: string) => intento && falta.includes(id);

  const reiniciar = () => {
    setCodigo("");
    setValores({});
    setGlobal(null);
    setNotas("");
    setIntento(false);
    setError(null);
    setGuardada(null);
  };

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault();
    setIntento(true);
    setError(null);
    if (falta.length > 0) {
      const id = falta[0];
      const destino = id === "codigo" ? document.getElementById("codigo") : document.querySelector<HTMLElement>(`#${id} [role=radio][tabindex='0']`);
      destino?.focus();
      return;
    }
    const payload: CataPayload = {
      codigo: codigo.trim(),
      catador: nombre,
      id_cliente: nuevoId(),
      fecha: new Date().toISOString(),
      calificacion_global: global as number,
      notas: notas.trim(),
      ...Object.fromEntries(atributos.map((a) => [a.clave, valores[a.clave] as number])),
    };
    setEnviando(true);
    try {
      const r = await api.crearCata(payload);
      setGuardada({ codigo: r.codigo, trazabilidad: r.codigo_trazabilidad });
      window.scrollTo({ top: 0 });
    } catch (err) {
      if (err instanceof ErrorApi) setError(`No se pudo guardar: ${err.message}`);
      else onPendiente(await guardarPendienteCata(payload)); // sin red: queda en el teléfono
    } finally {
      setEnviando(false);
    }
  };

  if (guardada) {
    return (
      <div className="mx-auto max-w-xl px-4 pb-12 pt-6">
        <h1 role="status" className="text-xl font-medium">Cata guardada</h1>
        <p className="mt-3 text-base [overflow-wrap:anywhere]">
          La cata quedó en la historia del lote <strong className="font-medium">{guardada.codigo}</strong>.
        </p>
        <p className="mt-1 text-sm text-suave tabular">{guardada.trazabilidad}</p>
        <div className="mt-8 space-y-2">
          <Boton grande className="w-full" onClick={reiniciar}>Registrar otra cata</Boton>
          <Boton grande variante="secundario" className="w-full" onClick={onCancelar}>Volver a mis lotes</Boton>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={enviar} noValidate className="mx-auto max-w-xl px-4 pb-48 pt-3">
      <button type="button" onClick={onCancelar} className="-ml-3 min-h-10 px-3 text-sm text-suave hover:bg-realce hover:text-texto">
        <span aria-hidden>← </span>Cancelar
      </button>
      <h1 className="mt-3 text-xl font-medium">Registrar cata</h1>
      <p className="mt-1 text-sm text-suave">Califica cada atributo de 1 a 5. Con teclado: flechas para cambiar y Enter para pasar al siguiente.</p>

      <div className="mt-6">
        <Campo
          id="codigo" ref={primerCampo} etiqueta="Lote" ayuda="Su nombre o su código de trazabilidad."
          valor={codigo} onCambio={setCodigo} modo="texto" mayusculas lista="lotes-cata"
          placeholder="Ej. L-2026-014" error={marca("codigo") ? "Falta este dato." : undefined}
        />
        <datalist id="lotes-cata">
          {lotes.slice(0, 40).flatMap((l) => [
            <option key={`n${l.id}`} value={l.codigo} label={l.codigo_trazabilidad} />,
            <option key={`t${l.id}`} value={l.codigo_trazabilidad} label={l.codigo} />,
          ])}
        </datalist>
      </div>

      <div className="mt-8 space-y-7 border-t border-linea pt-4">
        <h2 className="text-base font-medium">Atributos</h2>
        {atributos.map((a) => (
          <GrupoOpciones
            key={a.clave}
            id={a.clave}
            etiqueta={a.nombre}
            ayuda={a.ayuda}
            opciones={UNO_A_CINCO}
            valor={valores[a.clave] ?? null}
            onCambio={(v) => setValores((x) => ({ ...x, [a.clave]: v }))}
            alElegir={() => enfocarDespuesDe(a.clave)}
            falta={marca(a.clave)}
          />
        ))}
      </div>

      <div className="mt-8 space-y-5 border-t border-linea pt-4">
        <GrupoOpciones
          id="global"
          etiqueta="Calificación global"
          ayuda="De 0 (muy mala) a 10 (excelente)."
          opciones={CERO_A_DIEZ}
          valor={global}
          onCambio={setGlobal}
          alElegir={() => enfocarDespuesDe("global")}
          clasesColumnas="grid-cols-6 sm:grid-cols-11"
          falta={marca("global")}
        />
        <Campo id="notas" etiqueta="Notas (opcional)" valor={notas} onCambio={setNotas} modo="texto" ultimo placeholder="Ej. Notas de durazno, final corto" />
      </div>

      {error && <div className="mt-6"><ErrorCaja>{error}</ErrorCaja></div>}

      <div className="fixed inset-x-0 bottom-0 z-20 border-t border-linea bg-fondo px-4 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3">
        <div className="mx-auto max-w-xl">
          <div className="mb-2 flex items-center justify-between text-sm">
            <span className="tabular">{atributos.filter((a) => valores[a.clave] != null).length} de {atributos.length} atributos</span>
            {intento && falta.length > 0 && (
              <span className="font-medium text-rojo">{falta.length === 1 ? "Falta 1 dato" : `Faltan ${falta.length} datos`}</span>
            )}
          </div>
          <Boton type="submit" grande className="w-full" disabled={enviando}>
            {enviando ? "Guardando…" : "Guardar cata"}
          </Boton>
        </div>
      </div>
    </form>
  );
}
