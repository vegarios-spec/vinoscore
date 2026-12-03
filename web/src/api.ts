import type {
  Catalogos, CapturaPayload, CataPayload, Configuracion, Decision, LoteFicha, LoteResumen, Perilla,
  Resultado, Resumen, Simulacion, Variable,
} from "./tipos";

import { renovarTrasRechazo, salir, sesionActiva, tokenVigente } from "./sesion";

const BASE: string = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

export type RolUsuario = "enologa" | "direccion" | "consulta" | "admin";

export interface Yo {
  id: string;
  nombre: string;
  correo: string;
  rol: RolUsuario | "local";
  demo: boolean;
  con_sesion: boolean;
  puede: { capturar: boolean; decidir: boolean; administrar: boolean };
}

export interface UsuarioCuenta {
  id: string;
  correo: string;
  nombre: string;
  rol: RolUsuario | null;
  demo: boolean;
  activo: boolean;
  ultimo_acceso: string | null;
}

/** No hubo respuesta del servidor (sin conexión o servidor apagado). */
export class ErrorRed extends Error {
  constructor() {
    super("No hay conexión con el servidor.");
  }
}

/** El servidor respondió, pero rechazó la petición. */
export class ErrorApi extends Error {
  constructor(public status: number, mensaje: string) {
    super(mensaje);
  }
}

function mensajeDe(detalle: unknown): string {
  if (typeof detalle === "string") return detalle;
  if (Array.isArray(detalle)) {
    return detalle
      .map((d) => (d && typeof d === "object" && "campo" in d ? `${d.campo}: ${d.mensaje}` : String(d)))
      .join(". ");
  }
  return "El servidor no pudo procesar la petición.";
}

async function enviar(ruta: string, init: RequestInit | undefined, token: string | null): Promise<Response> {
  return fetch(BASE + ruta, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });
}

async function pedir<T>(ruta: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await enviar(ruta, init, sesionActiva ? await tokenVigente() : null);
    if (r.status === 401 && sesionActiva) {
      // El token pudo vencer justo ahora: un intento de renovarlo; si no se puede, a iniciar sesión.
      const nuevo = await renovarTrasRechazo();
      if (nuevo) r = await enviar(ruta, init, nuevo);
      if (r.status === 401) salir();
    }
  } catch {
    throw new ErrorRed();
  }
  if (!r.ok) {
    let detalle: unknown = null;
    try {
      detalle = (await r.json()).detail;
    } catch {
      /* respuesta sin JSON */
    }
    throw new ErrorApi(r.status, mensajeDe(detalle));
  }
  return (await r.json()) as T;
}

const enJson = (cuerpo: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(cuerpo) });

function query(params: Record<string, string | number | undefined | null>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") q.set(k, String(v));
  const s = q.toString();
  return s ? `?${s}` : "";
}

export const api = {
  yo: () => pedir<Yo>("/yo"),
  usuarios: () => pedir<UsuarioCuenta[]>("/usuarios"),
  crearUsuario: (u: { correo: string; nombre: string; rol: RolUsuario; demo: boolean; contrasena: string }) =>
    pedir<UsuarioCuenta>("/usuarios", enJson(u)),
  cambiarUsuario: (id: string, c: Partial<{ nombre: string; rol: RolUsuario; demo: boolean; activo: boolean; contrasena: string }>) =>
    pedir<UsuarioCuenta>(`/usuarios/${id}`, { method: "PATCH", body: JSON.stringify(c) }),
  variables: () => pedir<Variable[]>("/variables"),
  catalogos: () => pedir<Catalogos>("/catalogos"),
  crearCata: (p: CataPayload) => pedir<{ id: number; codigo: string; codigo_trazabilidad: string }>("/catas", enJson(p)),
  crearAnalisis: (p: CapturaPayload) => pedir<Resultado>("/analisis", enJson(p)),
  lotes: (f: { desde?: string; hasta?: string; tanque?: string; capturado_por?: string; semaforo?: string; orden?: string } = {}) =>
    pedir<LoteResumen[]>(`/lotes${query(f)}`),
  lote: (id: number) => pedir<LoteFicha>(`/lotes/${id}`),
  resumen: () => pedir<Resumen>("/resumen"),
  decidir: (lote_id: number, decision: Decision, quien: string, comentario: string) =>
    pedir("/decisiones", enJson({ lote_id, decision, quien, comentario })),
  configuracion: () => pedir<Configuracion>("/configuracion"),
  guardarConfiguracion: (c: Pick<Configuracion, "umbral_activo" | "costo_falso_premium" | "costo_bueno_perdido"> & { actualizado_por?: string }) =>
    pedir<Configuracion>("/configuracion", { method: "PUT", body: JSON.stringify(c) }),
  perilla: (costo_falso_premium: number, costo_bueno_perdido: number) =>
    pedir<Perilla>(`/perilla${query({ costo_falso_premium, costo_bueno_perdido })}`),
  simular: (lote_id: number, valores: Record<string, number>) =>
    pedir<Simulacion>("/simular", enJson({ lote_id, valores })),
  /** Descarga el CSV con la sesión (un enlace directo no puede llevar el token). */
  descargarCsv: async () => {
    const r = await enviar("/exportar.csv", undefined, sesionActiva ? await tokenVigente() : null);
    if (!r.ok) throw new ErrorApi(r.status, "No se pudo descargar el CSV.");
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = "vinoscore_lotes.csv";
    a.click();
    URL.revokeObjectURL(url);
  },
};
