import { useEffect, useMemo, useReducer, useState } from "react";
import { guardarLocal, leerLocal } from "./almacen";
import { ErrorApi, api } from "./api";
import type { Yo } from "./api";
import type { Cuenta, Rol } from "./Cabecera";
import { Login } from "./Login";
import { PermisosContext } from "./permisos";
import { alCambiarSesion, haySesion, salir, sesionActiva } from "./sesion";
import type { Catalogos, Variable } from "./tipos";
import { Boton, Cargando } from "./ui";
import { VistaEnologa } from "./vistas/Enologa";
import { VistaSergio } from "./vistas/Sergio";
import { VistaUsuarios } from "./vistas/Usuarios";

const LS_ROL = "vinoscore.rol";
const LS_NOMBRE = "vinoscore.nombre";
const LS_VARIABLES = "vinoscore.variables";
const LS_CATALOGOS = "vinoscore.catalogos";

function leerRol(): Rol {
  // Se puede abrir directo con ?rol=sergio (útil para compartir el enlace).
  const url = new URLSearchParams(location.search).get("rol");
  if (url === "sergio" || url === "enologa") return url;
  const guardado = leerLocal(LS_ROL);
  if (guardado === "sergio" || guardado === "enologa") return guardado;
  // La primera vez: en pantalla ancha se abre como Sergio; en el celular, como la enóloga.
  return window.matchMedia("(min-width: 1024px)").matches ? "sergio" : "enologa";
}

const TEXTO_ROL: Record<string, string> = {
  enologa: "Enóloga", direccion: "Dirección", consulta: "Consulta (solo lectura)", admin: "Administración",
};

/** Sin VITE_SUPABASE_URL funciona como siempre (local). Con ella: login, y la vista sale del rol de la cuenta. */
export default function App() {
  const [, redibujar] = useReducer((n: number) => n + 1, 0);
  useEffect(() => alCambiarSesion(redibujar), []);
  if (!sesionActiva) return <Contenido yo={null} />;
  if (!haySesion()) return <Login />;
  return <ConSesion />;
}

function ConSesion() {
  const [yo, setYo] = useState<Yo | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.yo().then(setYo).catch((e) => {
      if (e instanceof ErrorApi && e.status === 403) setError(e.message);
      else if (!(e instanceof ErrorApi && e.status === 401)) setError("No se pudo conectar con el servidor. Revisa tu conexión e inténtalo de nuevo.");
    });
  }, []);

  if (error)
    return (
      <>
        <Login aviso={error} />
        <div className="mx-auto max-w-md px-4"><Boton variante="secundario" onClick={salir}>Cerrar sesión</Boton></div>
      </>
    );
  if (!yo) return <Cargando texto="Entrando…" />;
  return <Contenido yo={yo} />;
}

function Contenido({ yo }: { yo: Yo | null }) {
  const [rolLocal, setRol] = useState<Rol>(leerRol);
  const [nombreLocal, setNombre] = useState(() => leerLocal(LS_NOMBRE) ?? "Enóloga");
  const [verUsuarios, setVerUsuarios] = useState(false);
  // Con sesión, la vista y el nombre salen de la cuenta; el selector de vista solo existe sin sesión.
  const conSesion = yo !== null && yo.con_sesion;
  const rol: Rol = conSesion ? (yo.rol === "enologa" ? "enologa" : "sergio") : rolLocal;
  const nombre = conSesion ? yo.nombre : nombreLocal;
  const permisos = useMemo(
    () => ({ decidir: yo?.puede.decidir ?? true, capturar: yo?.puede.capturar ?? true }), [yo]);
  const cuenta: Cuenta | undefined = conSesion
    ? {
        correo: yo.correo, rolTexto: TEXTO_ROL[yo.rol] ?? yo.rol, demo: yo.demo, onSalir: salir,
        onUsuarios: yo.puede.administrar ? () => setVerUsuarios(true) : undefined,
      }
    : undefined;
  const [variables, setVariables] = useState<Variable[] | null>(() => {
    try {
      return JSON.parse(leerLocal(LS_VARIABLES) ?? "null");
    } catch {
      return null;
    }
  });

  const [catalogos, setCatalogos] = useState<Catalogos | null>(() => {
    try {
      return JSON.parse(leerLocal(LS_CATALOGOS) ?? "null");
    } catch {
      return null;
    }
  });

  // Las listas (análisis, etapas, atributos de cata…) se guardan en el navegador para poder capturar sin conexión.
  useEffect(() => {
    api
      .variables()
      .then((v) => {
        setVariables(v);
        guardarLocal(LS_VARIABLES, JSON.stringify(v));
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    api
      .catalogos()
      .then((c) => {
        setCatalogos(c);
        guardarLocal(LS_CATALOGOS, JSON.stringify(c));
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => guardarLocal(LS_ROL, rolLocal), [rolLocal]);
  useEffect(() => guardarLocal(LS_NOMBRE, nombreLocal), [nombreLocal]);

  if (verUsuarios && yo?.puede.administrar) return <VistaUsuarios yoId={yo.id} onVolver={() => setVerUsuarios(false)} />;

  return (
    <PermisosContext.Provider value={permisos}>
      {rol === "enologa" ? (
        <VistaEnologa variables={variables} catalogos={catalogos} nombre={nombre} onNombre={setNombre} rol={rol} onRol={setRol} cuenta={cuenta} />
      ) : (
        <VistaSergio variables={variables} catalogos={catalogos} rol={rol} onRol={setRol} nombre={nombre} onNombre={setNombre} cuenta={cuenta} />
      )}
    </PermisosContext.Provider>
  );
}
