import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ErrorApi, api } from "../api";
import type { RolUsuario, UsuarioCuenta } from "../api";
import { Boton, Cargando, ErrorCaja } from "../ui";

const ROLES: { valor: RolUsuario; texto: string }[] = [
  { valor: "enologa", texto: "Enóloga (captura sus lotes)" },
  { valor: "direccion", texto: "Dirección (decide)" },
  { valor: "consulta", texto: "Consulta (solo lectura)" },
  { valor: "admin", texto: "Administración (usuarios)" },
];

/** Solo para el rol admin: dar de alta cuentas y cambiarles el rol. */
export function VistaUsuarios({ yoId, onVolver }: { yoId: string; onVolver: () => void }) {
  const [lista, setLista] = useState<UsuarioCuenta[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [nuevo, setNuevo] = useState({ correo: "", nombre: "", rol: "consulta" as RolUsuario, demo: false, contrasena: "" });

  const cargar = () => api.usuarios().then(setLista).catch((e) => setError(e instanceof ErrorApi ? e.message : "No se pudo cargar la lista."));
  useEffect(() => {
    void cargar();
  }, []);

  const correr = async (f: () => Promise<unknown>, ok: string) => {
    setError(null);
    setAviso(null);
    try {
      await f();
      setAviso(ok);
      await cargar();
    } catch (e) {
      setError(e instanceof ErrorApi ? e.message : "No se pudo guardar. Intenta de nuevo.");
    }
  };

  const crear = (e: FormEvent) => {
    e.preventDefault();
    void correr(async () => {
      await api.crearUsuario(nuevo);
      setNuevo({ ...nuevo, correo: "", nombre: "", contrasena: "" });
    }, "Usuario creado. Pásale su contraseña por un medio privado.");
  };

  return (
    <main className="mx-auto max-w-5xl px-4 py-6 lg:px-6">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-xl font-medium">Usuarios</h1>
        <Boton variante="secundario" onClick={onVolver}>Volver a los lotes</Boton>
      </div>
      {error && <ErrorCaja>{error}</ErrorCaja>}
      {aviso && <p role="status" className="mt-3 text-sm text-verde">{aviso}</p>}

      {lista === null ? (
        <Cargando />
      ) : (
        <div className="mt-4 overflow-x-auto border border-linea">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-linea text-xs text-suave">
              <tr>
                <th className="px-3 py-2 font-normal">Correo</th>
                <th className="px-3 py-2 font-normal">Nombre</th>
                <th className="px-3 py-2 font-normal">Rol</th>
                <th className="px-3 py-2 font-normal">Demostración</th>
                <th className="px-3 py-2 font-normal">Estado</th>
              </tr>
            </thead>
            <tbody>
              {lista.map((u) => (
                <tr key={u.id} className="border-b border-linea last:border-0">
                  <td className="px-3 py-2">{u.correo}</td>
                  <td className="px-3 py-2">{u.nombre}</td>
                  <td className="px-3 py-2">
                    <select
                      aria-label={`Rol de ${u.correo}`} value={u.rol ?? ""} disabled={u.id === yoId} className="campo !min-h-9"
                      onChange={(e) => void correr(() => api.cambiarUsuario(u.id, { rol: e.target.value as RolUsuario }), "Rol actualizado.")}
                    >
                      {u.rol === null && <option value="">Sin rol</option>}
                      {ROLES.map((r) => <option key={r.valor} value={r.valor}>{r.texto}</option>)}
                    </select>
                  </td>
                  <td className="px-3 py-2">{u.demo ? "Sí" : "No"}</td>
                  <td className="px-3 py-2">
                    <Boton
                      variante="secundario" className="!min-h-9" disabled={u.id === yoId}
                      onClick={() => void correr(() => api.cambiarUsuario(u.id, { activo: !u.activo }), u.activo ? "Cuenta desactivada." : "Cuenta activada.")}
                    >
                      {u.activo ? "Desactivar" : "Activar"}
                    </Boton>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <form onSubmit={crear} className="mt-6 grid gap-3 border border-linea bg-superficie p-4 sm:grid-cols-2">
        <h2 className="text-sm font-medium sm:col-span-2">Dar de alta a alguien</h2>
        <label className="text-sm">Correo
          <input type="email" required value={nuevo.correo} onChange={(e) => setNuevo({ ...nuevo, correo: e.target.value })} className="campo mt-1" />
        </label>
        <label className="text-sm">Nombre (sale en las capturas)
          <input required maxLength={80} value={nuevo.nombre} onChange={(e) => setNuevo({ ...nuevo, nombre: e.target.value })} className="campo mt-1" />
        </label>
        <label className="text-sm">Rol
          <select value={nuevo.rol} onChange={(e) => setNuevo({ ...nuevo, rol: e.target.value as RolUsuario })} className="campo mt-1">
            {ROLES.map((r) => <option key={r.valor} value={r.valor}>{r.texto}</option>)}
          </select>
        </label>
        <label className="text-sm">Contraseña inicial (mínimo 10 caracteres)
          <input type="password" required minLength={10} maxLength={72} autoComplete="new-password" value={nuevo.contrasena}
            onChange={(e) => setNuevo({ ...nuevo, contrasena: e.target.value })} className="campo mt-1" />
        </label>
        <label className="flex items-center gap-2 text-sm sm:col-span-2">
          <input type="checkbox" checked={nuevo.demo} onChange={(e) => setNuevo({ ...nuevo, demo: e.target.checked })} />
          Cuenta de demostración (solo ve y crea datos DEMO)
        </label>
        <div className="sm:col-span-2"><Boton type="submit">Crear usuario</Boton></div>
      </form>
    </main>
  );
}
