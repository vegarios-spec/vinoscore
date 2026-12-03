import { Boton } from "./ui";
import { Panel } from "./Panel";
import { QR } from "./QR";
import type { Etapa } from "./tipos";

export interface DatosEtiqueta {
  codigo: string;
  codigo_trazabilidad: string;
  tanque: string;
  variedad: string | null;
  anada: number | null;
  etapa?: Etapa | null;
}

/**
 * Etiqueta imprimible para pegar en el tanque o la barrica: el QR (contiene solo el código de
 * trazabilidad, no un enlace, para que siga sirviendo si cambia la dirección de la app), el
 * código en letras grandes para dictarlo por teléfono y el nombre del lote.
 * Al imprimir solo sale la etiqueta (ver @media print en index.css).
 */
export function EtiquetaQR({ lote, onCerrar }: { lote: DatosEtiqueta; onCerrar: () => void }) {
  const identidad = [lote.variedad, lote.anada, lote.tanque && `Tanque ${lote.tanque}`].filter(Boolean).join(" · ");
  return (
    <Panel etiqueta={`Etiqueta del lote ${lote.codigo}`} onCerrar={onCerrar}>
      <h2 className="text-lg font-medium">Etiqueta del lote</h2>
      <p className="mt-1 text-sm text-suave">
        Imprímela y pégala en el tanque o la barrica. El QR contiene el código de trazabilidad.
      </p>

      {/* Lo único que se imprime. Colores fijos: blanco y negro, en cualquier tema. */}
      <div
        id="etiqueta-imprimible"
        data-testid="etiqueta"
        className="mt-5 w-[300px] max-w-full border-2 border-black bg-white p-4 text-black"
      >
        <div className="flex justify-center">
          <QR texto={lote.codigo_trazabilidad} tamano={220} />
        </div>
        <p data-testid="etiqueta-codigo" className="mt-3 text-center text-xl font-semibold tabular tracking-wide">
          {lote.codigo_trazabilidad}
        </p>
        <p className="mt-1 text-center text-sm font-medium [overflow-wrap:anywhere]">Lote {lote.codigo}</p>
        {identidad && <p className="mt-0.5 text-center text-xs">{identidad}</p>}
      </div>

      <div className="mt-5 flex flex-wrap gap-2">
        <Boton onClick={() => window.print()}>Imprimir etiqueta</Boton>
        <Boton variante="secundario" onClick={onCerrar}>Cerrar</Boton>
      </div>
    </Panel>
  );
}
