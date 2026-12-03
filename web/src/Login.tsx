import { useState } from "react";
import type { FormEvent } from "react";
import { CORREO_DEMO_DIRECCION, CORREO_DEMO_ENOLOGA, ErrorSesion, entrarConContrasena, pedirEnlaceMagico } from "./sesion";
import { Boton } from "./ui";

/** Pantalla de entrada. El modo demostración solo rellena el correo: la contraseña no está en el código. */
export function Login({ aviso }: { aviso?: string }) {
  const [correo, setCorreo] = useState("");
  const [contrasena, setContrasena] = useState("");
  const [modo, setModo] = useState<"contrasena" | "enlace">("contrasena");
  const [trabajando, setTrabajando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [enviado, setEnviado] = useState(false);

  const entrar = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setTrabajando(true);
    try {
      if (modo === "contrasena") await entrarConContrasena(correo, contrasena);
      else {
        await pedirEnlaceMagico(correo);
        setEnviado(true);
      }
    } catch (err) {
      setError(err instanceof ErrorSesion ? err.message : "No se pudo iniciar sesión.");
    } finally {
      setTrabajando(false);
    }
  };

  const demo = (c: string) => {
    setModo("contrasena");
    setCorreo(c);
    setContrasena("");
    document.getElementById("contrasena")?.focus();
  };

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-4 py-10">
      <h1 className="text-2xl font-semibold tracking-tight">VinoScore</h1>
      <p className="mt-1 text-sm text-suave">Inicia sesión para ver y capturar lotes.</p>
      {aviso && <p role="status" className="mt-4 border-l-2 border-ambar pl-3 text-sm">{aviso}</p>}

      <form onSubmit={entrar} className="mt-6 space-y-4 border border-linea bg-superficie p-4">
        <label className="block text-sm">
          Correo
          <input
            type="email" required autoComplete="username" value={correo} onChange={(e) => setCorreo(e.target.value)}
            className="campo mt-1" inputMode="email"
          />
        </label>
        {modo === "contrasena" && (
          <label className="block text-sm">
            Contraseña
            <input
              id="contrasena" type="password" required autoComplete="current-password" value={contrasena}
              onChange={(e) => setContrasena(e.target.value)} className="campo mt-1"
            />
          </label>
        )}
        {error && <p role="alert" className="border-l-2 border-rojo pl-3 text-sm font-medium">{error}</p>}
        {enviado && <p role="status" className="border-l-2 border-verde pl-3 text-sm">Listo: revisa tu correo y abre el enlace desde este mismo dispositivo.</p>}
        <Boton type="submit" grande disabled={trabajando} className="w-full">
          {trabajando ? "Un momento…" : modo === "contrasena" ? "Entrar" : "Enviarme un enlace"}
        </Boton>
        <button
          type="button" className="text-sm text-suave underline underline-offset-2 hover:text-texto"
          onClick={() => {
            setModo(modo === "contrasena" ? "enlace" : "contrasena");
            setError(null);
            setEnviado(false);
          }}
        >
          {modo === "contrasena" ? "Prefiero que me mande un enlace al correo" : "Prefiero entrar con contraseña"}
        </button>
      </form>

      <section aria-labelledby="demo" className="mt-6 border border-linea p-4">
        <h2 id="demo" className="text-sm font-medium">Modo demostración</h2>
        <p className="mt-1 text-xs text-suave">
          Para probar la app con lotes de ejemplo (no son de la bodega). Elige un perfil y escribe la contraseña que te dieron.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Boton type="button" variante="secundario" onClick={() => demo(CORREO_DEMO_ENOLOGA)}>Probar como enóloga</Boton>
          <Boton type="button" variante="secundario" onClick={() => demo(CORREO_DEMO_DIRECCION)}>Probar como dirección</Boton>
        </div>
      </section>
    </main>
  );
}
