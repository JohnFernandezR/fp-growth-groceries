# FP-Growth desde cero: reglas de asociación sobre *Groceries*

Trabajo de **Ingeniería de Datos (Prueba 2)** · Técnica: reglas de asociación · Algoritmo asignado: **FP-Growth**
Integrantes: Enrique Pincheira y John Fernandez

Implementación propia (sin librerías de minería de datos) de FP-Growth y de la generación de reglas de asociación, siguiendo *Introduction to Data Mining* (Tan, Steinbach, Karpatne y Kumar, 2.ª ed. Global Edition), Cap. 4, §4.1–4.3 y §4.6–4.7. El informe en PDF está en [`report/informe.pdf`](report/informe.pdf).

- **Video demostrativo (máx. 3 min):** https://drive.google.com/file/d/1yrYeCFLr7CgKzeQZLCHl-f9q2mzmWzBS/view

## Qué hace

1. **Construye el FP-tree** en dos pasadas (conteo de ítems → filtrado y ordenamiento por soporte decreciente → inserción de cada transacción como ruta).
2. **Extrae los conjuntos de ítems frecuentes** de forma recursiva (de menor a mayor soporte): rutas de prefijo → FP-tree condicional → recursión sobre el sufijo. No genera candidatos.
3. **Genera las reglas** `X → Y` con poda por confianza (Teorema 4.2 del libro) y calcula soporte, confianza y **lift**.

## Estructura

```
fp_growth.py        # FPNode, FPTree, fp_growth(), generate_rules(), load_transactions()
main.py             # experimento sobre Groceries: CSVs, barrido de minsup y figura
validate.py         # pruebas de corrección (libro, fuerza bruta, mlxtend)
ejemplo_libro.py    # reproduce el FP-tree de la Fig. 4.24 del libro (docs/fptree_ejemplo.*)
data/groceries.csv  # 9 835 transacciones, 169 productos (una transacción por línea)
results/            # salidas de main.py (las del informe)
docs/               # diagramas (flujo del algoritmo, FP-tree del ejemplo)
report/             # informe en PDF
```

## Dependencias

Python ≥ 3.9. El algoritmo (`fp_growth.py`) usa **solo la biblioteca estándar**.

```bash
pip install -r requirements.txt        # matplotlib, solo para la figura
pip install -r requirements-dev.txt    # opcional: pandas + mlxtend para validate.py
```

## Ejecución

```bash
python main.py                                   # parámetros del informe: minsup=0.01, minconf=0.30
python main.py --min-support 0.005 --min-confidence 0.5
python main.py --data mi_archivo.csv             # cualquier CSV con una transacción por línea
python validate.py                               # pruebas de corrección
python ejemplo_libro.py                          # ejemplo de la Fig. 4.24 del libro
```

Parámetros de `main.py`: `--data`, `--min-support` (fracción, por defecto 0.01), `--min-confidence` (por defecto 0.30), `--top`, `--outdir`, `--no-figures`.

### Resultados esperados (`python main.py`)

| Medida | Valor |
|---|---|
| Transacciones / productos distintos | 9 835 / 169 |
| Ítems frecuentes (minsup = 0.01, σ ≥ 99) | 88 |
| FP-tree | 19 494 nodos (40 055 ocurrencias → compresión 51.3 %) |
| Árboles condicionales | 72 |
| Conjuntos frecuentes (tamaños 1 / 2 / 3) | 333 (88 / 213 / 32) |
| Reglas con confianza ≥ 0.30 | 125 |

El algoritmo es determinista: estos conteos se reproducen exactamente (los tiempos dependen del equipo). `python main.py` escribe en `results/`: `itemsets_frecuentes.csv`, `reglas.csv`, `barrido.csv`, `resumen.json` y `fig_resultados.png/.pdf`.

## Validación (`python validate.py`)

- Ejemplo del libro (Figs. 4.24 y 4.27): estructura del FP-tree y conjuntos con sufijo *e*.
- 30 bases sintéticas aleatorias: mismos conjuntos y soportes que la enumeración por fuerza bruta; mismas reglas que la enumeración exhaustiva de particiones.
- *Groceries* con minsup 0.02 y 0.01: conjuntos y soportes idénticos a `mlxtend.fpgrowth`, mismo número de reglas que `association_rules`.

## Formato de datos

Un archivo de texto, una transacción por línea, productos separados por coma. Se eliminan espacios y productos repetidos dentro de una transacción.

## Datos y referencias

- *Groceries*: Hahsler, Hornik y Reutterer (2006), un mes de ventas de un supermercado. La copia CSV proviene de `github.com/stedy/Machine-Learning-with-R-datasets`.
- Han, Pei y Yin (2000). *Mining frequent patterns without candidate generation*. SIGMOD.
- Tan et al. (2019). *Introduction to Data Mining*, 2.ª ed. Global Edition. Pearson.

