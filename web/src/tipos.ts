export type Semaforo = "verde" | "amarillo" | "rojo";
export type Decision = "Premium" | "Mandar a cata" | "Estándar";
export type Etapa = "vendimia" | "fermentacion" | "malolactica" | "crianza" | "filtrado" | "embotellado";
export type Estado = Etapa | "vendido";

export interface Variable {
  clave: string;
  nombre: string;
  unidad: string;
  decimales: number;
  ayuda: string;
  rango_normal: [number, number];
  rango_dato: [number, number];
}

export interface Razon {
  variable: string;
  nombre: string;
  valor: number;
  nivel: "alto" | "bajo";
  efecto: "favorece" | "resta" | "neutro";
  texto: string;
}

export interface Resultado {
  lote_id: number;
  analisis_id: number;
  codigo: string;
  codigo_trazabilidad: string;
  tanque: string;
  evaluado: boolean;
  probabilidad: number | null;
  semaforo: Semaforo | null;
  etiqueta: string | null;
  razones: Razon[];
  advertencias: string[];
  faltantes: string[];
  faltantes_nombres: string[];
  /** "Sin evaluación: faltan X variables del modelo" cuando no se pudo evaluar. */
  mensaje_evaluacion: string | null;
  version_modelo: string | null;
  nota: string;
}

export interface LoteResumen {
  id: number;
  codigo: string;
  codigo_trazabilidad: string;
  tanque: string;
  fecha: string;
  es_demo: boolean;
  capturado_por: string;
  variedad: string | null;
  anada: number | null;
  tipo_vino: string | null;
  estado: Estado | null;
  analisis_id: number | null;
  probabilidad: number | null;
  semaforo: Semaforo | null;
  etiqueta: string | null;
  mensaje_evaluacion: string | null;
  decision_actual: Decision | null;
}

export type TipoItem = "proceso" | "analisis" | "cata" | "almacenamiento" | "decision";

/** Una línea de la historia del lote (el servidor ya las entrega en orden). */
export interface ItemTiempo {
  tipo: TipoItem;
  fecha: string;
  titulo: string;
  detalle: string;
  semaforo: Semaforo | null;
}

export interface DecisionRegistro {
  id: number;
  lote_id: number;
  decision: Decision;
  quien: string;
  fecha: string;
  comentario: string;
  version_modelo: string | null;
}

export interface LoteFicha extends LoteResumen {
  region: string | null;
  estilo: string | null;
  destino_propuesto: "reserva" | "consumo_fresco" | null;
  melga: string | null;
  valores: Record<string, number>;
  otros: Record<string, number>;
  faltantes: string[];
  razones: Razon[];
  advertencias: string[];
  version_modelo: string | null;
  analisis_fecha: string | null;
  decisiones: DecisionRegistro[];
  linea_tiempo: ItemTiempo[];
  nota: string;
}

export interface OtroAnalisis {
  clave: string;
  nombre: string;
  unidad: string;
  decimales: number;
  min: number;
  max: number;
  ayuda: string;
}

export interface AtributoCata {
  clave: string;
  nombre: string;
  ayuda: string;
}

/** Listas que da GET /catalogos para armar las pantallas. */
export interface Catalogos {
  etapas: { clave: Etapa; nombre: string }[];
  estados: { clave: Estado; nombre: string }[];
  tipos_vino: string[];
  destinos: { clave: string; nombre: string }[];
  atributos_cata: AtributoCata[];
  otros_analisis: OtroAnalisis[];
  variedades: { nombre: string; abreviatura: string; tipo_vino: string | null }[];
  trazabilidad: { formato: string; ejemplo: string; valle: string; region: string };
}

export interface Configuracion {
  umbral_activo: number;
  costo_falso_premium: number;
  costo_bueno_perdido: number;
  actualizado: string;
  actualizado_por: string;
}

export interface Resumen {
  desde: string;
  lotes_semana: number;
  verdes: number;
  amarillos: number;
  rojos: number;
  sin_decision: number;
  umbral_activo: number;
}

export interface FilaPerilla {
  umbral: number;
  VP: number;
  FP: number;
  FN: number;
  VN: number;
  costo_por_100_lotes: number;
  falsos_premium_por_100: number;
  buenos_perdidos_por_100: number;
  marcados_premium_por_100: number;
  precision: number | null;
  recall: number | null;
  de_cada_100_premium: number | null;
}

export interface Perilla {
  costo_falso_premium: number;
  costo_bueno_perdido: number;
  umbral_recomendado: number;
  recomendado: FilaPerilla;
  filas: FilaPerilla[];
  frase: string;
  umbral_activo: number;
  nota: string;
}

export interface Simulacion {
  probabilidad: number;
  semaforo: Semaforo;
  etiqueta: string;
  probabilidad_original: number | null;
  cambio: number | null;
  razones: Razon[];
  advertencias: string[];
  valores: Record<string, number>;
}

/** Cuerpo de POST /analisis. Los análisis que no se capturaron simplemente no se envían. */
export type CapturaPayload = {
  codigo: string;
  tanque: string;
  capturado_por: string;
  id_cliente: string;
  fecha: string;
  variedad: string;
  anada: number;
  melga?: string;
  etapa: Etapa;
} & Record<string, number | string | undefined>;

/** Cuerpo de POST /catas */
export interface CataPayload {
  codigo: string; // nombre del lote o su código de trazabilidad
  catador: string;
  id_cliente: string;
  fecha: string;
  calificacion_global: number;
  notas: string;
  [atributo: string]: number | string | undefined;
}
