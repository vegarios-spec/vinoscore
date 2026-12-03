CREATE TABLE analisis (
	id INTEGER NOT NULL, 
	lote_id INTEGER NOT NULL, 
	id_cliente VARCHAR(64), 
	capturado_por VARCHAR(80) NOT NULL, 
	fecha DATETIME NOT NULL, 
	fixed_acidity FLOAT NOT NULL, 
	volatile_acidity FLOAT NOT NULL, 
	citric_acid FLOAT NOT NULL, 
	residual_sugar FLOAT NOT NULL, 
	chlorides FLOAT NOT NULL, 
	free_sulfur_dioxide FLOAT NOT NULL, 
	total_sulfur_dioxide FLOAT NOT NULL, 
	density FLOAT NOT NULL, 
	"pH" FLOAT NOT NULL, 
	sulphates FLOAT NOT NULL, 
	alcohol FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(lote_id) REFERENCES lotes (id), 
	UNIQUE (id_cliente)
);
CREATE TABLE configuracion (
	id INTEGER NOT NULL, 
	umbral_activo FLOAT NOT NULL, 
	costo_falso_premium FLOAT NOT NULL, 
	costo_bueno_perdido FLOAT NOT NULL, 
	actualizado DATETIME NOT NULL, 
	actualizado_por VARCHAR(80) NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE decisiones (
	id INTEGER NOT NULL, 
	lote_id INTEGER NOT NULL, 
	decision VARCHAR(30) NOT NULL, 
	quien VARCHAR(80) NOT NULL, 
	fecha DATETIME NOT NULL, 
	comentario TEXT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(lote_id) REFERENCES lotes (id)
);
CREATE TABLE lotes (
	id INTEGER NOT NULL, 
	codigo VARCHAR(60) NOT NULL, 
	tanque VARCHAR(60) NOT NULL, 
	fecha DATETIME NOT NULL, 
	es_demo BOOLEAN NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE predicciones (
	id INTEGER NOT NULL, 
	analisis_id INTEGER NOT NULL, 
	probabilidad FLOAT NOT NULL, 
	semaforo VARCHAR(10) NOT NULL, 
	umbral_usado FLOAT NOT NULL, 
	razones JSON NOT NULL, 
	advertencias JSON NOT NULL, 
	version_modelo VARCHAR(40) NOT NULL, 
	fecha DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (analisis_id), 
	FOREIGN KEY(analisis_id) REFERENCES analisis (id)
);
CREATE INDEX ix_analisis_lote_id ON analisis (lote_id);
CREATE INDEX ix_decisiones_lote_id ON decisiones (lote_id);
CREATE UNIQUE INDEX ix_lotes_codigo ON lotes (codigo);
CREATE INDEX ix_lotes_fecha ON lotes (fecha);
CREATE INDEX ix_lotes_tanque ON lotes (tanque);
CREATE INDEX ix_predicciones_probabilidad ON predicciones (probabilidad);
