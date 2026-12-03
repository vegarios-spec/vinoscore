import { createContext, useContext } from "react";

/** Qué puede hacer quien tiene la sesión abierta. Sin sesión (modo local) puede todo. */
export interface Permisos {
  decidir: boolean;
  capturar: boolean;
}

export const PermisosContext = createContext<Permisos>({ decidir: true, capturar: true });
export const usePermisos = () => useContext(PermisosContext);
