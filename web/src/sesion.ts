/**
 * Inicio de sesión con Supabase Auth (GoTrue) por REST. Sin librerías: son cuatro llamadas.
 *
 * - VITE_SUPABASE_URL y VITE_SUPABASE_ANON_KEY van en el panel del hosting de la web. La clave
 *   "anon" es PÚBLICA por diseño (queda dentro del código de la web); lo que protege los datos
 *   es la API, que valida el JWT, y las reglas por fila (RLS) de la base.
 * - Sin VITE_SUPABASE_URL la web funciona como antes (computadora local, sin sesión).
 * - Aquí nunca hay contraseñas: el modo demostración solo rellena el correo.
 */
import { guardarLocal, leerLocal } from "./almacen";

const URL_SB: string = (import.meta.env.VITE_SUPABASE_URL ?? "").replace(/\/$/, "");
const CLAVE_ANON: string = import.meta.env.VITE_SUPABASE_ANON_KEY ?? "";
const LS = "vinoscore.sesion";

export const sesionActiva = URL_SB !== "";
export const CORREO_DEMO_ENOLOGA: string = import.meta.env.VITE_DEMO_ENOLOGA ?? "demo-enologa@vinoscore.demo";
export const CORREO_DEMO_DIRECCION: string = import.meta.env.VITE_DEMO_DIRECCION ?? "demo-sergio@vinoscore.demo";

interface Sesion {
  access_token: string;
  refresh_token: string;
  /** Segundos desde 1970 en que vence el access_token. */
  expira: number;
}

/** El servicio de cuentas rechazó la petición (contraseña incorrecta, límite de correos…). */
export class ErrorSesion extends Error {}

let actual: Sesion | null = null;
let renovando: Promise<Sesion | null> | null = null;
const oyentes = new Set<() => void>();

function avisar() {
  oyentes.forEach((f) => f());
}

export function alCambiarSesion(f: () => void): () => void {
  oyentes.add(f);
  return () => oyentes.delete(f);
}

function guardar(s: Sesion | null) {
  actual = s;
  guardarLocal(LS, s ? JSON.stringify(s) : "");
  avisar();
}

function leerGuardada(): Sesion | null {
  try {
    const s = JSON.parse(leerLocal(LS) || "null");
    return s && typeof s.access_token === "string" && typeof s.refresh_token === "string" ? s : null;
  } catch {
    return null;
  }
}

function deRespuesta(d: { access_token: string; refresh_token: string; expires_in?: number; expires_at?: number }): Sesion {
  const expira = d.expires_at ?? Math.floor(Date.now() / 1000) + (d.expires_in ?? 3600);
  return { access_token: d.access_token, refresh_token: d.refresh_token, expira };
}

async function gotrue(ruta: string, cuerpo: unknown, query = ""): Promise<Record<string, unknown>> {
  let r: Response;
  try {
    r = await fetch(`${URL_SB}/auth/v1${ruta}${query}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", apikey: CLAVE_ANON },
      body: JSON.stringify(cuerpo),
    });
  } catch {
    throw new ErrorSesion("No hay conexión con el servicio de cuentas.");
  }
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) {
    const crudo = String(datos.error_description ?? datos.msg ?? datos.message ?? "");
    if (r.status === 400 && /invalid login/i.test(crudo)) throw new ErrorSesion("Correo o contraseña incorrectos.");
    if (r.status === 429 || /rate limit/i.test(crudo)) throw new ErrorSesion("Demasiados intentos. Espera un minuto e inténtalo de nuevo.");
    throw new ErrorSesion(crudo || "No se pudo iniciar sesión.");
  }
  return datos;
}

export async function entrarConContrasena(correo: string, contrasena: string): Promise<void> {
  const d = await gotrue("/token", { email: correo.trim(), password: contrasena }, "?grant_type=password");
  guardar(deRespuesta(d as never));
}

/** Manda un enlace al correo. `shouldCreateUser: false`: solo entra quien la administración ya dio de alta. */
export async function pedirEnlaceMagico(correo: string): Promise<void> {
  await gotrue("/otp", { email: correo.trim(), create_user: false }, `?redirect_to=${encodeURIComponent(location.origin)}`);
}

/** Si la web se abrió desde el enlace del correo, la sesión viene en el #fragmento de la URL. */
function tomarSesionDelEnlace(): void {
  const h = new URLSearchParams(location.hash.replace(/^#/, ""));
  const access = h.get("access_token");
  const refresh = h.get("refresh_token");
  if (!access || !refresh) return;
  guardar(deRespuesta({ access_token: access, refresh_token: refresh, expires_in: Number(h.get("expires_in") ?? 3600) }));
  history.replaceState(null, "", location.pathname + location.search);
}

async function renovar(): Promise<Sesion | null> {
  if (!actual) return null;
  renovando ??= (async () => {
    try {
      const d = await gotrue("/token", { refresh_token: actual!.refresh_token }, "?grant_type=refresh_token");
      const s = deRespuesta(d as never);
      guardar(s);
      return s;
    } catch (e) {
      // Sin conexión no se cierra la sesión (se puede seguir capturando sin red); si el servicio
      // rechaza el token de renovación, sí.
      if (!(e instanceof ErrorSesion && /conexión/.test(e.message))) guardar(null);
      return null;
    } finally {
      renovando = null;
    }
  })();
  return renovando;
}

/** El token vigente (lo renueva un minuto antes de que venza), o null si no hay sesión. */
export async function tokenVigente(): Promise<string | null> {
  if (!sesionActiva || !actual) return null;
  if (actual.expira - 60 > Date.now() / 1000) return actual.access_token;
  return (await renovar())?.access_token ?? actual?.access_token ?? null;
}

/** Tras un 401 del servidor: un intento de renovar; devuelve el token nuevo o null. */
export async function renovarTrasRechazo(): Promise<string | null> {
  return (await renovar())?.access_token ?? null;
}

export function haySesion(): boolean {
  return actual !== null;
}

export function salir(): void {
  guardar(null);
}

export function iniciarSesion(): void {
  if (!sesionActiva) return;
  tomarSesionDelEnlace();
  actual ??= leerGuardada();
}
