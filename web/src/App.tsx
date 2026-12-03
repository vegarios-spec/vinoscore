import { useEffect, useState } from "react";
import { guardarLocal, leerLocal } from "./almacen";
import { api } from "./api";
import type { Rol } from "./Cabecera";
import type { Catalogos, Variable } from "./tipos";
import { VistaEnologa } from "./vistas/Enologa";
import { VistaSergio } from "./vistas/Sergio";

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

export default function App() {
  const [rol, setRol] = useState<Rol>(leerRol);
  const [nombre, setNombre] = useState(() => leerLocal(LS_NOMBRE) ?? "Enóloga");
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

  useEffect(() => guardarLocal(LS_ROL, rol), [rol]);
  useEffect(() => guardarLocal(LS_NOMBRE, nombre), [nombre]);

  return rol === "enologa" ? (
    <VistaEnologa variables={variables} catalogos={catalogos} nombre={nombre} onNombre={setNombre} rol={rol} onRol={setRol} />
  ) : (
    <VistaSergio variables={variables} catalogos={catalogos} rol={rol} onRol={setRol} nombre={nombre} onNombre={setNombre} />
  );
}
