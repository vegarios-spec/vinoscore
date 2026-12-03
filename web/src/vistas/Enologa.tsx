import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { guardarLocal, leerLocal } from "../almacen";
import { api, ErrorApi } from "../api";
import { Cabecera } from "../Cabecera";
import type { Cuenta, Rol } from "../Cabecera";
import { EtiquetaQR } from "../Etiqueta";
import { Campo } from "../Campo";
import { enfocarDespuesDe } from "../teclado";
import { RegistrarCata } from "./Cata";
import {
  descartarPendiente, EVENTO, guardarPendiente, listarPendientes, nombrePendiente, nuevoId, sincronizar,
} from "../offline";
import type { Pendiente } from "../offline";
import type { Catalogos, CapturaPayload, Etapa, Razon, Semaforo, Variable } from "../tipos";
import {
  Avisos, BarraProbabilidad, Boton, Cargando, ErrorCaja, GrupoOpciones, InsigniaDemo, InsigniaSemaforo,
  ListaRazones, Marcador, Vacio,
} from "../ui";
import { SEMAFORO, fechaHora, fechaRelativa, fraseProbabilidad, leerNumero, num, pct } from "../util";

// ------------------------------------------------------------------ conexión
function useEnLinea() {
  const [enLinea, setEnLinea] = useState(navigator.onLine);
  useEffect(() => {
    const si = () => setEnLinea(true);
    const no = () => setEnLinea(false);
    window.addEventListener("online", si);
    window.addEventListener("offline", no);
    return () => {
      window.removeEventListener("online", si);
      window.removeEventListener("offline", no);
    };
  }, []);
  return enLinea;
}

function usePendientes() {
  const [pendientes, setPendientes] = useState<Pendiente[]>([]);
  const recargar = useCallback(() => {
    listarPendientes().then(setPendientes).catch(() => setPendientes([]));
  }, []);
  useEffect(() => {
    recargar();
    window.addEventListener(EVENTO, recargar);
    return () => window.removeEventListener(EVENTO, recargar);
  }, [recargar]);
  return pendientes;
}

function BannerConexion({ enLinea, pendientes }: { enLinea: boolean; pendientes: Pendiente[] }) {
  const [enviando, setEnviando] = useState(false);
  const porEnviar = pendientes.filter((p) => !p.error);

  // Sincroniza al volver la red y, mientras haya pendientes, cada 20 segundos.
  useEffect(() => {
    if (!enLinea || porEnviar.length === 0) return;
    sincronizar();
    const t = setInterval(() => sincronizar(), 20000);
    return () => clearInterval(t);
  }, [enLinea, porEnviar.length]);

  if (!enLinea) {
    return (
      <div role="status" className="border-l-2 border-ambar bg-superficie px-4 py-3 text-sm">
        <p className="font-medium">Sin conexión</p>
        <p className="text-suave">
          Se puede seguir capturando: cada lote se guarda en el teléfono y se envía solo al volver la red.
          {porEnviar.length > 0 && ` Pendientes: ${porEnviar.length}.`}
        </p>
      </div>
    );
  }
  if (porEnviar.length > 0) {
    return (
      <div role="status" className="flex flex-wrap items-center justify-between gap-3 border border-linea bg-superficie px-4 py-3 text-sm">
        <p>
          <strong className="font-medium tabular">{porEnviar.length}</strong> {porEnviar.length === 1 ? "captura espera" : "capturas esperan"} conexión para enviarse.
        </p>
        <Boton
          variante="secundario"
          disabled={enviando}
          onClick={async () => {
            setEnviando(true);
            await sincronizar();
            setEnviando(false);
          }}
        >
          {enviando ? "Enviando…" : "Enviar ahora"}
        </Boton>
      </div>
    );
  }
  return null;
}

// --------------------------------------------------------------- captura
const GRUPOS: { titulo: string; claves: string[] }[] = [
  { titulo: "Lo básico", claves: ["density", "alcohol", "pH"] },
  { titulo: "Acidez", claves: ["fixed_acidity", "volatile_acidity", "citric_acid"] },
  { titulo: "Azúcar, sal y sulfatos", claves: ["residual_sugar", "chlorides", "sulphates"] },
  { titulo: "Azufre", claves: ["free_sulfur_dioxide", "total_sulfur_dioxide"] },
];

function agrupar(variables: Variable[]) {
  const usadas = new Set(GRUPOS.flatMap((g) => g.claves));
  const grupos = GRUPOS.map((g) => ({
    titulo: g.titulo,
    vars: g.claves.map((c) => variables.find((v) => v.clave === c)).filter((v): v is Variable => !!v),
  })).filter((g) => g.vars.length > 0);
  const otras = variables.filter((v) => !usadas.has(v.clave));
  if (otras.length) grupos.push({ titulo: "Otros análisis", vars: otras });
  return grupos;
}

const fueraDeRango = (v: number, x: Variable) => v < x.rango_normal[0] || v > x.rango_normal[1];

type Vista =
  | { tipo: "inicio" }
  | { tipo: "captura" }
  | { tipo: "cata"; codigo?: string }
  | { tipo: "resultado"; datos: DatosResultado }
  | { tipo: "pendiente"; p: Pendiente };

interface DatosResultado {
  codigo: string;
  codigo_trazabilidad: string;
  tanque: string;
  variedad: string | null;
  anada: number | null;
  probabilidad: number | null; // null: el lote no tiene evaluación
  semaforo: Semaforo | null;
  mensaje: string | null; // "Sin evaluación: faltan X variables del modelo"
  faltantes: string[]; // nombres de las variables del modelo que faltan
  razones: Razon[];
  advertencias: string[];
  nota: string;
  extra?: string; // por ejemplo, la decisión de Sergio
  guardadoAhora: boolean;
}

// ----------------------------------------------------------- identidad del lote
interface Identidad {
  variedad: string;
  anada: string;
  melga: string;
  etapa: Etapa | null;
}
const LS_IDENTIDAD = "vinoscore.identidad";

/** La identidad del último lote capturado: variedad, añada, melga y etapa se recuerdan para no repetirlas. */
function leerIdentidad(etapas: Etapa[]): Identidad {
  try {
    const j = JSON.parse(leerLocal(LS_IDENTIDAD) ?? "null");
    if (j && typeof j === "object") {
      return {
        variedad: String(j.variedad ?? ""),
        anada: String(j.anada ?? ""),
        melga: String(j.melga ?? ""),
        etapa: etapas.includes(j.etapa) ? j.etapa : null,
      };
    }
  } catch {
    /* sin memoria: formulario vacío */
  }
  return { variedad: "", anada: "", melga: "", etapa: null };
}

/** "2027" es 2027; "27" también (se entiende 2027). Cualquier otra cosa no es una añada. */
function leerAnada(texto: string): number | null {
  const t = texto.trim();
  if (/^\d{4}$/.test(t)) {
    const n = Number(t);
    return n >= 1990 && n <= 2100 ? n : null;
  }
  return /^\d{2}$/.test(t) ? 2000 + Number(t) : null;
}

function Captura({
  variables, catalogos, nombre, onCancelar, onEvaluado, onPendiente,
}: {
  variables: Variable[];
  catalogos: Catalogos;
  nombre: string;
  onCancelar: () => void;
  onEvaluado: (d: DatosResultado) => void;
  onPendiente: (p: Pendiente) => void;
}) {
  const etapas = useMemo(() => catalogos.etapas.map((e) => e.clave), [catalogos]);
  const recordada = useMemo(() => leerIdentidad(etapas), [etapas]);
  const hayRecuerdo = recordada.variedad !== "" || recordada.anada !== "" || recordada.etapa !== null;

  const [codigo, setCodigo] = useState("");
  const [tanque, setTanque] = useState("");
  const [variedad, setVariedad] = useState(recordada.variedad);
  const [anada, setAnada] = useState(recordada.anada);
  const [melga, setMelga] = useState(recordada.melga);
  const [etapa, setEtapa] = useState<Etapa | null>(recordada.etapa);
  const [textos, setTextos] = useState<Record<string, string>>({});
  const [intento, setIntento] = useState(false);
  const [confirmaIncompleto, setConfirmaIncompleto] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const grupos = useMemo(() => agrupar(variables), [variables]);
  const otros = catalogos.otros_analisis;
  const primerCampo = useRef<HTMLInputElement>(null);

  useEffect(() => primerCampo.current?.focus(), []);

  const cambiarTexto = (clave: string, t: string) => {
    setTextos((x) => ({ ...x, [clave]: t }));
    setConfirmaIncompleto(false); // si cambia algo, hay que volver a confirmar
  };

  const numeros = useMemo(() => {
    const out: Record<string, number | null> = {};
    for (const v of variables) out[v.clave] = leerNumero(textos[v.clave] ?? "");
    for (const o of otros) out[o.clave] = leerNumero(textos[o.clave] ?? "");
    return out;
  }, [textos, variables, otros]);

  const capturados = variables.filter((v) => numeros[v.clave] !== null).length;
  const otrosCapturados = otros.filter((o) => numeros[o.clave] !== null).length;
  const faltanModelo = variables.length - capturados;
  const anadaNumero = leerAnada(anada);

  /** Lo que impide guardar, en el orden en que se ve en pantalla. Que falten variables del modelo NO impide guardar. */
  const problemas = useMemo(() => {
    const p: { id: string; texto: string }[] = [];
    if (codigo.trim() === "") p.push({ id: "codigo", texto: "Falta este dato." });
    if (variedad.trim() === "") p.push({ id: "variedad", texto: "Falta este dato." });
    if (anadaNumero === null) {
      p.push({ id: "anada", texto: anada.trim() === "" ? "Falta este dato." : "Escribe el año, por ejemplo 2027." });
    }
    if (etapa === null) p.push({ id: "etapa", texto: "Falta este dato." });
    for (const v of variables) {
      if ((textos[v.clave] ?? "").trim() !== "" && numeros[v.clave] === null) {
        p.push({ id: v.clave, texto: "Escribe un número, por ejemplo 0.45." });
      }
    }
    for (const o of otros) {
      const n = numeros[o.clave];
      if ((textos[o.clave] ?? "").trim() !== "" && n === null) {
        p.push({ id: o.clave, texto: "Escribe un número, por ejemplo 0.45." });
      } else if (n !== null && (n < o.min || n > o.max)) {
        p.push({ id: o.clave, texto: `Debe estar entre ${num(o.min, 0)} y ${num(o.max, 0)} ${o.unidad}.` });
      }
    }
    if (capturados + otrosCapturados === 0) p.push({ id: variables[0]?.clave ?? "codigo", texto: "Captura al menos un análisis." });
    return p;
  }, [codigo, variedad, anada, anadaNumero, etapa, textos, numeros, variables, otros, capturados, otrosCapturados]);
  const textoDe = (id: string) => (intento ? problemas.find((x) => x.id === id)?.texto : undefined);

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault();
    setIntento(true);
    setError(null);
    if (problemas.length > 0) {
      // El foco va al primer problema (se calcula aquí: los campos marcados todavía no se han vuelto a pintar).
      const id = problemas[0].id;
      const destino = id === "etapa" ? document.querySelector<HTMLElement>("#etapa [role=radio][tabindex='0']") : document.getElementById(id);
      destino?.focus();
      return;
    }
    // Faltan variables del modelo: no se bloquea, pero se avisa y se pide confirmar (nunca se inventa un valor).
    if (faltanModelo > 0 && !confirmaIncompleto) {
      setConfirmaIncompleto(true);
      return;
    }
    const lleno = Object.fromEntries(
      [...variables.map((v) => v.clave), ...otros.map((o) => o.clave)]
        .filter((c) => numeros[c] !== null)
        .map((c) => [c, numeros[c] as number]),
    );
    const payload = {
      codigo: codigo.trim(),
      tanque: tanque.trim(),
      capturado_por: nombre,
      id_cliente: nuevoId(),
      fecha: new Date().toISOString(),
      variedad: variedad.trim(),
      anada: anadaNumero as number,
      ...(melga.trim() ? { melga: melga.trim() } : {}),
      etapa: etapa as Etapa,
      ...lleno,
    } as CapturaPayload;
    // Se recuerdan para el siguiente lote, aunque esta captura se quede esperando conexión.
    guardarLocal(LS_IDENTIDAD, JSON.stringify({ variedad: variedad.trim(), anada: String(anadaNumero), melga: melga.trim(), etapa }));

    setEnviando(true);
    try {
      const r = await api.crearAnalisis(payload);
      onEvaluado({
        codigo: r.codigo, codigo_trazabilidad: r.codigo_trazabilidad, tanque: r.tanque,
        variedad: variedad.trim(), anada: anadaNumero, probabilidad: r.probabilidad, semaforo: r.semaforo,
        mensaje: r.mensaje_evaluacion, faltantes: r.faltantes_nombres, razones: r.razones,
        advertencias: r.advertencias, nota: r.nota, guardadoAhora: true,
      });
    } catch (err) {
      if (err instanceof ErrorApi) setError(`No se pudo guardar: ${err.message}`);
      else onPendiente(await guardarPendiente(payload)); // sin red: queda en el teléfono
    } finally {
      setEnviando(false);
    }
  };

  const total = variables.length;
  const ultimaClave = otros.at(-1)?.clave ?? grupos.at(-1)?.vars.at(-1)?.clave;
  return (
    <form onSubmit={enviar} noValidate className={`mx-auto max-w-xl px-4 pt-3 ${confirmaIncompleto ? "pb-72" : "pb-48"}`}>
      <button type="button" onClick={onCancelar} className="-ml-3 min-h-10 px-3 text-sm text-suave hover:bg-realce hover:text-texto">
        <span aria-hidden>← </span>Cancelar captura
      </button>
      <h1 className="mt-3 text-xl font-medium">Lote nuevo</h1>

      <fieldset className="mt-6 space-y-5 border-t border-linea pt-4">
        <legend className="float-left mb-1 w-full text-base font-medium">Identidad del lote</legend>
        <p className="clear-both text-sm text-suave">
          {hayRecuerdo
            ? "Variedad, añada, melga y etapa son las del último lote que capturaste. Cámbialas si este es distinto."
            : "Variedad, añada, melga y etapa se recuerdan para el siguiente lote."}
        </p>
        <Campo id="codigo" ref={primerCampo} etiqueta="Código del lote" valor={codigo} onCambio={setCodigo} error={textoDe("codigo")} modo="texto" mayusculas placeholder="Ej. L-2026-014" />
        <Campo id="tanque" etiqueta="Tanque (opcional)" valor={tanque} onCambio={setTanque} modo="texto" mayusculas placeholder="Ej. T-03" />
        <Campo id="variedad" etiqueta="Variedad" valor={variedad} onCambio={setVariedad} error={textoDe("variedad")} modo="texto" lista="variedades-lista" capitalizar="words" placeholder="Ej. Malbec" />
        <datalist id="variedades-lista">
          {catalogos.variedades.map((v) => (
            <option key={v.nombre} value={v.nombre} />
          ))}
        </datalist>
        <Campo id="anada" etiqueta="Añada" ayuda="El año de la vendimia." valor={anada} onCambio={setAnada} error={textoDe("anada")} modo="entero" maxLength={4} placeholder="Ej. 2027" />
        <Campo id="melga" etiqueta="Melga (opcional)" valor={melga} onCambio={setMelga} modo="texto" mayusculas placeholder="Ej. M03" />
        <GrupoOpciones
          id="etapa"
          etiqueta="Etapa"
          ayuda="En qué etapa está el lote al tomar la muestra."
          opciones={catalogos.etapas.map((e) => ({ valor: e.clave, texto: e.nombre }))}
          valor={etapa}
          onCambio={setEtapa}
          alElegir={() => enfocarDespuesDe("etapa")}
          clasesColumnas="grid-cols-2 sm:grid-cols-3"
          falta={!!textoDe("etapa")}
        />
      </fieldset>

      {grupos.map((g) => (
        <fieldset key={g.titulo} className="mt-8 space-y-5 border-t border-linea pt-4">
          <legend className="float-left mb-4 w-full text-base font-medium">{g.titulo}</legend>
          {g.vars.map((v) => {
            const n = numeros[v.clave];
            return (
              <Campo
                key={v.clave}
                id={v.clave}
                etiqueta={v.nombre}
                unidad={v.unidad}
                ayuda={v.ayuda}
                normal={`Normal: ${num(v.rango_normal[0], v.decimales)} – ${num(v.rango_normal[1], v.decimales)}${v.unidad ? ` ${v.unidad}` : ""}`}
                valor={textos[v.clave] ?? ""}
                onCambio={(t) => cambiarTexto(v.clave, t)}
                error={textoDe(v.clave)}
                ultimo={v.clave === ultimaClave}
                aviso={n !== null && fueraDeRango(n, v) ? "Se ve fuera de lo normal. Revisa que esté bien capturado." : undefined}
              />
            );
          })}
        </fieldset>
      ))}

      {otros.length > 0 && (
        <fieldset className="mt-8 space-y-5 border-t border-linea pt-4">
          <legend className="float-left mb-1 w-full text-base font-medium">Otros análisis (opcional)</legend>
          <p className="clear-both text-sm text-suave">
            Se guardan con el lote, pero el modelo todavía no los usa. Déjalos vacíos si no los mediste.
          </p>
          {otros.map((o) => (
            <Campo
              key={o.clave}
              id={o.clave}
              etiqueta={o.nombre}
              unidad={o.unidad}
              ayuda={o.ayuda}
              valor={textos[o.clave] ?? ""}
              onCambio={(t) => cambiarTexto(o.clave, t)}
              error={textoDe(o.clave)}
              ultimo={o.clave === ultimaClave}
            />
          ))}
        </fieldset>
      )}

      {error && <div className="mt-6"><ErrorCaja>{error}</ErrorCaja></div>}

      {/* Barra fija: avance y botón de guardar */}
      <div className="fixed inset-x-0 bottom-0 z-20 border-t border-linea bg-fondo px-4 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3">
        <div className="mx-auto max-w-xl">
          {confirmaIncompleto && (
            <div role="alert" className="mb-3 border-l-2 border-ambar bg-superficie px-4 py-3 text-sm">
              <p className="font-medium">
                {faltanModelo === 1 ? "Falta 1 variable del modelo." : `Faltan ${faltanModelo} variables del modelo.`}
              </p>
              <p className="text-suave">
                Se guarda igual, pero el lote quedará <strong className="font-medium text-texto">sin evaluación</strong> hasta
                que tenga las {total}. No se inventa ningún valor.
              </p>
            </div>
          )}
          <div className="mb-2 flex items-center justify-between text-sm">
            <span className="tabular">
              {capturados} de {total} análisis del modelo{otrosCapturados > 0 && ` y ${otrosCapturados} ${otrosCapturados === 1 ? "otro" : "otros"}`}
            </span>
            {intento && problemas.length > 0 && (
              <span className="font-medium text-rojo">{problemas.length === 1 ? "Falta 1 dato" : `Faltan ${problemas.length} datos`}</span>
            )}
          </div>
          <div className="mb-3 h-1 bg-linea" aria-hidden>
            <div className="h-full bg-texto transition-[width]" style={{ width: `${(capturados / total) * 100}%` }} />
          </div>
          <Boton type="submit" grande className="w-full" disabled={enviando}>
            {enviando ? "Guardando…" : confirmaIncompleto ? "Guardar sin evaluar" : "Guardar y evaluar"}
          </Boton>
        </div>
      </div>
    </form>
  );
}

// ------------------------------------------------------------------ resultado
function PantallaResultado({
  d, onInicio, onNuevo, onCata,
}: { d: DatosResultado; onInicio: () => void; onNuevo: () => void; onCata: () => void }) {
  const [umbral, setUmbral] = useState<number | null>(null);
  const [etiqueta, setEtiqueta] = useState(false);
  useEffect(() => {
    api.configuracion().then((c) => setUmbral(c.umbral_activo)).catch(() => undefined);
  }, []);
  // Al aparecer el resultado, el foco pasa al resumen: quien usa lector de pantalla oye el semáforo y la probabilidad.
  const resumen = useRef<HTMLDivElement>(null);
  useEffect(() => resumen.current?.focus(), []);
  const evaluado = d.probabilidad !== null && d.semaforo !== null;

  return (
    <div className="mx-auto max-w-xl px-4 pb-12 pt-6">
      <p className="text-sm text-suave [overflow-wrap:anywhere]">
        Lote <span className="font-medium text-texto">{d.codigo}</span>
        {d.tanque && <>, tanque {d.tanque}</>}
      </p>

      {/* El código que se escribe o se pega en el tanque: se puede dictar por teléfono. */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border border-linea px-4 py-3">
        <div>
          <p className="text-xs text-suave">Código de trazabilidad</p>
          <p data-testid="codigo-trazabilidad" className="text-base font-semibold tabular tracking-wide">{d.codigo_trazabilidad}</p>
        </div>
        <Boton variante="secundario" onClick={() => setEtiqueta(true)}>Etiqueta QR</Boton>
      </div>

      {evaluado ? (
        <div
          ref={resumen}
          role="group"
          aria-label={`Resultado: ${SEMAFORO[d.semaforo as Semaforo].etiqueta}, ${pct(d.probabilidad as number)}`}
          tabIndex={-1}
          className="mt-5 border-y border-linea py-6 outline-none"
        >
          <div className="flex items-end justify-between gap-4">
            <p className="text-2xl font-medium leading-none tabular">{pct(d.probabilidad as number)}</p>
            <InsigniaSemaforo semaforo={d.semaforo} tam={12} />
          </div>
          <div className="mt-4">
            <BarraProbabilidad p={d.probabilidad as number} semaforo={d.semaforo as Semaforo} umbral={umbral ?? 0.5} alto={8} />
          </div>
          <h1 className="mt-4 text-base font-medium">{SEMAFORO[d.semaforo as Semaforo].significado}</h1>
          <p className="mt-1 text-sm text-suave">{fraseProbabilidad(d.probabilidad as number)}</p>
          {umbral !== null && <p className="mt-1 text-xs text-suave">La línea marca la regla activa: Prometedor desde {pct(umbral)}.</p>}
        </div>
      ) : (
        // El análisis se guardó, pero al modelo le faltan variables: se dice cuáles y no se inventa nada.
        <div ref={resumen} role="group" aria-label="Sin evaluación" tabIndex={-1} className="mt-5 border-y border-linea py-6 outline-none">
          <p className="flex items-center gap-2 text-sm font-medium"><Marcador tipo="pendiente" tam={12} /> Sin evaluación</p>
          <h1 className="mt-3 text-base font-medium">{d.mensaje ?? "Sin evaluación"}</h1>
          {d.faltantes.length > 0 && <p className="mt-2 text-sm">Faltan: {d.faltantes.join(", ")}.</p>}
          <p className="mt-2 text-sm text-suave">
            El análisis quedó guardado. El modelo necesita las 11 variables para evaluar un lote y no se rellenó ningún valor.
            Cuando captures un análisis completo, el lote se evaluará.
          </p>
        </div>
      )}

      <div className="mt-6 space-y-6">
        {d.extra && <p className="border-l-2 border-texto pl-3 text-sm">{d.extra}</p>}
        <Avisos avisos={d.advertencias} />
        {evaluado && <ListaRazones razones={d.razones} nota={d.nota} nivel={2} />}
        <div className="space-y-2 pt-2">
          {d.guardadoAhora && (
            <Boton grande className="w-full" onClick={onNuevo}>
              Capturar otro lote
            </Boton>
          )}
          <Boton grande variante="secundario" className="w-full" onClick={onCata}>
            Registrar cata de este lote
          </Boton>
          <Boton grande variante="secundario" className="w-full" onClick={onInicio}>
            Volver a mis lotes
          </Boton>
        </div>
      </div>
      {etiqueta && (
        <EtiquetaQR
          lote={{ codigo: d.codigo, codigo_trazabilidad: d.codigo_trazabilidad, tanque: d.tanque, variedad: d.variedad, anada: d.anada }}
          onCerrar={() => setEtiqueta(false)}
        />
      )}
    </div>
  );
}

function PantallaPendiente({ p, onInicio, onNuevo }: { p: Pendiente; onInicio: () => void; onNuevo: () => void }) {
  const titulo = useRef<HTMLHeadingElement>(null);
  useEffect(() => titulo.current?.focus(), []);
  const esCata = p.tipo === "cata";
  return (
    <div className="mx-auto max-w-xl px-4 pb-12 pt-6">
      <p className="flex items-center gap-2 text-sm text-suave">
        <Marcador tipo="pendiente" tam={12} /> Sin conexión
      </p>
      <h1 ref={titulo} tabIndex={-1} className="mt-4 text-xl font-medium outline-none">Guardado en tu teléfono</h1>
      <p className="mt-3 text-base [overflow-wrap:anywhere]">
        {esCata ? "La cata del lote " : "El lote "}
        <strong className="font-medium">{p.payload.codigo}</strong> se enviará solo en cuanto vuelva la red.
        {esCata ? " Quedará en la historia del lote." : " Su resultado aparecerá en la lista de lotes."}
      </p>
      <div className="mt-8 space-y-2">
        <Boton grande className="w-full" onClick={onNuevo}>
          {esCata ? "Registrar otra cata" : "Capturar otro lote"}
        </Boton>
        <Boton grande variante="secundario" className="w-full" onClick={onInicio}>
          Volver a mis lotes
        </Boton>
      </div>
    </div>
  );
}

// -------------------------------------------------------------------- inicio
function Inicio({
  nombre, pendientes, enLinea, onCapturar, onCata, onAbrir,
}: {
  nombre: string;
  pendientes: Pendiente[];
  enLinea: boolean;
  onCapturar: () => void;
  onCata: () => void;
  onAbrir: (id: number) => void;
}) {
  const [lotes, setLotes] = useState<Awaited<ReturnType<typeof api.lotes>> | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let vigente = true;
    setError(false);
    api
      .lotes({ capturado_por: nombre, orden: "fecha" })
      .then((l) => vigente && setLotes(l))
      .catch(() => vigente && setError(true));
    return () => {
      vigente = false;
    };
  }, [nombre, pendientes.length]);

  const hoy = lotes ? lotes.filter((l) => new Date(l.fecha).toDateString() === new Date().toDateString()).length : 0;

  return (
    <div className="mx-auto max-w-xl px-4 pb-16 pt-6">
      <h1 className="text-xl font-medium [overflow-wrap:anywhere]">Lotes de {nombre || "la enóloga"}</h1>
      <p className="mt-1 text-sm text-suave">
        {lotes === null ? " " : hoy > 0 ? `Hoy: ${hoy} ${hoy === 1 ? "lote capturado" : "lotes capturados"}.` : "Todavía no hay capturas hoy."}
      </p>

      <div className="mt-5 space-y-3">
        <BannerConexion enLinea={enLinea} pendientes={pendientes} />
        <Boton grande className="w-full" onClick={onCapturar}>
          Capturar lote nuevo
        </Boton>
        <Boton grande variante="secundario" className="w-full" onClick={onCata}>
          Registrar cata
        </Boton>
      </div>

      <h2 className="mt-10 text-base font-medium">Recientes</h2>

      {pendientes.length > 0 && (
        <ul className="mt-2 divide-y divide-linea border-t border-linea">
          {pendientes.map((p) => (
            <li key={p.id_cliente} className="flex items-center gap-3 py-3">
              <Marcador tipo="pendiente" />
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{nombrePendiente(p)}</p>
                <p className="text-xs text-suave">{p.error ? `No se pudo enviar: ${p.error}` : "Esperando conexión para enviarse"}</p>
              </div>
              {p.error && (
                <Boton variante="fantasma" onClick={() => descartarPendiente(p.id_cliente)}>
                  Descartar
                </Boton>
              )}
            </li>
          ))}
        </ul>
      )}

      {error && <div className="mt-3"><ErrorCaja>No se pudieron cargar los lotes. Revisa la conexión.</ErrorCaja></div>}
      {!lotes && !error && <Cargando />}
      {lotes && lotes.length === 0 && pendientes.length === 0 && (
        <div className="mt-3">
          <Vacio titulo="Aquí aparecerán los lotes capturados">Captura el primero con el botón de arriba; el resultado sale al instante.</Vacio>
        </div>
      )}
      {lotes && lotes.length > 0 && (
        <ul className={`divide-y divide-linea border-y border-linea ${pendientes.length ? "" : "mt-2"}`}>
          {lotes.slice(0, 15).map((l) => (
            <li key={l.id}>
              <button onClick={() => onAbrir(l.id)} className="flex min-h-16 w-full items-center gap-3 py-3 text-left hover:bg-realce">
                <Marcador tipo={l.semaforo ?? "pendiente"} />
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-2 font-medium">
                    <span className="truncate">{l.codigo}</span>
                    {l.es_demo && <InsigniaDemo />}
                  </span>
                  <span className="block truncate text-xs text-suave tabular">{l.codigo_trazabilidad}</span>
                  <span className="block truncate text-xs text-suave">
                    {[l.tanque && `Tanque ${l.tanque}`, fechaRelativa(l.fecha)].filter(Boolean).join(", ")}
                  </span>
                </span>
                <span className="shrink-0 text-right">
                  {l.probabilidad !== null && <span className="block font-medium tabular">{pct(l.probabilidad)}</span>}
                  <span className="block text-xs text-suave">{l.semaforo ? SEMAFORO[l.semaforo].etiqueta : "Sin evaluación"}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// ----------------------------------------------------------------- la vista
export function VistaEnologa({
  variables, catalogos, nombre, onNombre, rol, onRol, cuenta,
}: {
  variables: Variable[] | null;
  catalogos: Catalogos | null;
  nombre: string;
  onNombre: (n: string) => void;
  cuenta?: Cuenta;
  rol: Rol;
  onRol: (r: Rol) => void;
}) {
  const [vista, setVista] = useState<Vista>({ tipo: "inicio" });
  const [cargandoLote, setCargandoLote] = useState(false);
  const [errorLote, setErrorLote] = useState(false);
  const enLinea = useEnLinea();
  const pendientes = usePendientes();

  const ir = (v: Vista) => {
    setVista(v);
    window.scrollTo({ top: 0 });
  };

  const abrirLote = async (id: number) => {
    setCargandoLote(true);
    setErrorLote(false);
    try {
      const f = await api.lote(id);
      ir({
        tipo: "resultado",
        datos: {
          codigo: f.codigo, codigo_trazabilidad: f.codigo_trazabilidad, tanque: f.tanque, variedad: f.variedad,
          anada: f.anada, probabilidad: f.probabilidad, semaforo: f.semaforo, mensaje: f.mensaje_evaluacion,
          faltantes: f.faltantes.map((c) => variables?.find((v) => v.clave === c)?.nombre ?? c),
          razones: f.razones, advertencias: f.advertencias, nota: f.nota, guardadoAhora: false,
          extra: f.decision_actual ? `Dirección lo marcó como ${f.decision_actual} (${fechaHora(f.decisiones[0].fecha)}).` : undefined,
        },
      });
    } catch {
      setErrorLote(true);
    } finally {
      setCargandoLote(false);
    }
  };

  const sinFormulario = (
    <div className="mx-auto max-w-xl px-4 pt-6">
      <ErrorCaja>No se pudo cargar el formulario. Conéctate una vez a internet para descargar la lista de análisis.</ErrorCaja>
    </div>
  );

  return (
    <>
      <Cabecera rol={rol} onRol={onRol} nombre={nombre} onNombre={onNombre} cuenta={cuenta} />
      <main>
        {errorLote && <div className="mx-auto max-w-xl px-4 pt-4"><ErrorCaja>No se pudo abrir el lote.</ErrorCaja></div>}
        {cargandoLote && <Cargando texto="Abriendo el lote…" />}
        {vista.tipo === "inicio" && (
          <Inicio
            nombre={nombre} pendientes={pendientes} enLinea={enLinea}
            onCapturar={() => ir({ tipo: "captura" })} onCata={() => ir({ tipo: "cata" })} onAbrir={abrirLote}
          />
        )}
        {vista.tipo === "captura" &&
          (variables && catalogos ? (
            <Captura
              variables={variables}
              catalogos={catalogos}
              nombre={nombre}
              onCancelar={() => ir({ tipo: "inicio" })}
              onEvaluado={(datos) => ir({ tipo: "resultado", datos })}
              onPendiente={(p) => ir({ tipo: "pendiente", p })}
            />
          ) : (
            sinFormulario
          ))}
        {vista.tipo === "cata" &&
          (catalogos ? (
            <RegistrarCata
              catalogos={catalogos}
              nombre={nombre}
              codigoInicial={vista.codigo}
              onCancelar={() => ir({ tipo: "inicio" })}
              onPendiente={(p) => ir({ tipo: "pendiente", p })}
            />
          ) : (
            sinFormulario
          ))}
        {vista.tipo === "resultado" && (
          <PantallaResultado
            d={vista.datos}
            onInicio={() => ir({ tipo: "inicio" })}
            onNuevo={() => ir({ tipo: "captura" })}
            onCata={() => ir({ tipo: "cata", codigo: vista.datos.codigo })}
          />
        )}
        {vista.tipo === "pendiente" && (
          <PantallaPendiente
            p={vista.p}
            onInicio={() => ir({ tipo: "inicio" })}
            onNuevo={() => ir({ tipo: vista.p.tipo === "cata" ? "cata" : "captura" })}
          />
        )}
      </main>
    </>
  );
}
