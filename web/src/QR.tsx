import { useMemo } from "react";
import { encode } from "uqr";

/**
 * Código QR como imagen vectorial: módulos negros sobre blanco con el margen de 4 módulos que
 * piden los lectores. Siempre negro sobre blanco, también en el tema oscuro, para que se lea.
 * Se dibuja con elementos SVG (sin HTML en texto) y con la biblioteca `uqr` (sin dependencias).
 */
export function QR({ texto, tamano = 220 }: { texto: string; tamano?: number }) {
  const { path, lado } = useMemo(() => {
    const margen = 4;
    const qr = encode(texto, { ecc: "M", border: 0 });
    let d = "";
    qr.data.forEach((fila, y) =>
      fila.forEach((negro, x) => {
        if (negro) d += `M${x + margen} ${y + margen}h1v1h-1z`;
      }),
    );
    return { path: d, lado: qr.size + margen * 2 };
  }, [texto]);

  return (
    <svg
      role="img"
      aria-label={`Código QR del código de trazabilidad ${texto}`}
      width={tamano}
      height={tamano}
      viewBox={`0 0 ${lado} ${lado}`}
      shapeRendering="crispEdges"
    >
      <rect width={lado} height={lado} fill="#ffffff" />
      <path d={path} fill="#000000" />
    </svg>
  );
}
