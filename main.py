"""
Experimento principal: FP-Growth + reglas de asociación sobre Groceries.

Uso:
    python main.py                                  # parámetros del informe
    python main.py --min-support 0.005 --min-confidence 0.5
    python main.py --data otro.csv                  # cualquier CSV de transacciones

Genera en results/:
    itemsets_frecuentes.csv, reglas.csv, barrido.csv, resumen.json,
    fig_resultados.png / .pdf
"""

import argparse
import csv
import json
import os
import time

from fp_growth import fmt, fp_growth, generate_rules, load_transactions


def main() -> None:
    ap = argparse.ArgumentParser(description="FP-Growth + reglas de asociación")
    ap.add_argument("--data", default="data/groceries.csv")
    ap.add_argument("--min-support", type=float, default=0.01)
    ap.add_argument("--min-confidence", type=float, default=0.30)
    ap.add_argument("--top", type=int, default=10, help="reglas a mostrar por consola")
    ap.add_argument("--outdir", default="results")
    ap.add_argument("--no-figures", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    tx = load_transactions(args.data)
    n = len(tx)
    n_items = len({i for t in tx for i in t})
    print(f"Transacciones: {n} | ítems distintos: {n_items} | "
          f"ítems por transacción (media): {sum(map(len, tx)) / n:.2f}")

    # ---------------- ejecución principal
    t0 = time.perf_counter()
    freq, stats = fp_growth(tx, args.min_support)
    t_fp = time.perf_counter() - t0
    t0 = time.perf_counter()
    rules = generate_rules(freq, n, args.min_confidence)
    t_rules = time.perf_counter() - t0

    by_size = {}
    for s in freq:
        by_size[len(s)] = by_size.get(len(s), 0) + 1
    print(f"\nminsup = {args.min_support} (σ >= {stats['min_count']} transacciones) | "
          f"minconf = {args.min_confidence}")
    print(f"Ítems frecuentes (1-itemsets): {stats['n_frequent_items']}")
    print(f"FP-tree: {stats['tree_nodes']} nodos para {stats['item_occurrences']} "
          f"ocurrencias de ítems frecuentes "
          f"(compresión {1 - stats['tree_nodes'] / stats['item_occurrences']:.1%})")
    print(f"Árboles condicionales construidos: {stats['conditional_trees']}")
    print(f"Conjuntos de ítems frecuentes: {len(freq)}  por tamaño: {dict(sorted(by_size.items()))}")
    print(f"Reglas (minconf): {len(rules)}")
    print(f"Tiempo FP-Growth: {t_fp:.3f} s | generación de reglas: {t_rules:.3f} s")

    print(f"\nTop {args.top} reglas por lift:")
    for r in rules[: args.top]:
        print(f"  {fmt(r['antecedent'])} -> {fmt(r['consequent'])}  "
              f"sup={r['support']:.4f} conf={r['confidence']:.3f} lift={r['lift']:.2f}")

    # ---------------- archivos de salida
    with open(f"{args.outdir}/itemsets_frecuentes.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["itemset", "tamano", "conteo", "soporte"])
        for s, c in sorted(freq.items(), key=lambda kv: (-kv[1], sorted(kv[0]))):
            w.writerow([fmt(s), len(s), c, f"{c / n:.6f}"])
    with open(f"{args.outdir}/reglas.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["antecedente", "consecuente", "conteo", "soporte", "confianza", "lift"])
        for r in rules:
            w.writerow([fmt(r["antecedent"]), fmt(r["consequent"]), r["count"],
                        f"{r['support']:.6f}", f"{r['confidence']:.6f}", f"{r['lift']:.6f}"])

    # ---------------- barrido de sensibilidad
    sweep = []
    for ms in (0.03, 0.02, 0.015, 0.01, 0.0075, 0.005):
        t0 = time.perf_counter()
        f, st = fp_growth(tx, ms)
        dt = time.perf_counter() - t0
        sweep.append({
            "min_support": ms, "min_count": st["min_count"],
            "items_frecuentes": st["n_frequent_items"], "itemsets": len(f),
            "reglas": len(generate_rules(f, n, args.min_confidence)),
            "nodos_fp_tree": st["tree_nodes"], "arboles_condicionales": st["conditional_trees"],
            "tiempo_s": round(dt, 3),
        })
    with open(f"{args.outdir}/barrido.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sweep[0]))
        w.writeheader()
        w.writerows(sweep)
    print("\nBarrido de minsup (minconf = %.2f):" % args.min_confidence)
    print("  minsup  σmin  itemsets  reglas  nodos  cond.  t(s)")
    for s in sweep:
        print(f"  {s['min_support']:<7} {s['min_count']:<5} {s['itemsets']:<9} {s['reglas']:<7} "
              f"{s['nodos_fp_tree']:<6} {s['arboles_condicionales']:<6} {s['tiempo_s']}")

    summary = {
        "transacciones": n, "items_distintos": n_items,
        "min_support": args.min_support, "min_count": stats["min_count"],
        "min_confidence": args.min_confidence,
        "items_frecuentes": stats["n_frequent_items"],
        "nodos_fp_tree": stats["tree_nodes"], "ocurrencias": stats["item_occurrences"],
        "arboles_condicionales": stats["conditional_trees"],
        "itemsets_frecuentes": len(freq), "itemsets_por_tamano": by_size,
        "reglas": len(rules),
    }
    with open(f"{args.outdir}/resumen.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)

    if not args.no_figures and rules:
        make_figure(rules, args.outdir, args.min_support, args.min_confidence)
    print(f"\nResultados escritos en {args.outdir}/")


def make_figure(rules, outdir, minsup, minconf):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    ink, ink2, grid = "#191919", "#666666", "#e6e6e6"
    blue = "#257de0"
    cmap = LinearSegmentedColormap.from_list("lift", ["#d6e6fa", "#257de0", "#0b3a73"])
    plt.rcParams.update({"font.size": 7.5, "axes.edgecolor": ink2, "text.color": ink,
                         "axes.labelcolor": ink2, "xtick.color": ink2, "ytick.color": ink2})

    fig = plt.figure(figsize=(7.2, 2.7))
    a = fig.add_axes([0.065, 0.17, 0.215, 0.68])
    cax = fig.add_axes([0.305, 0.17, 0.011, 0.68])
    b = fig.add_axes([0.665, 0.17, 0.30, 0.68])

    # (a) soporte vs confianza, color = lift
    sc = a.scatter([r["support"] for r in rules], [r["confidence"] for r in rules],
                   c=[r["lift"] for r in rules], cmap=cmap, s=14, edgecolor="white",
                   linewidth=0.5)
    a.set_xlabel("soporte")
    a.set_ylabel("confianza")
    a.grid(color=grid, linewidth=0.6)
    a.set_axisbelow(True)
    for s_ in ("top", "right"):
        a.spines[s_].set_visible(False)
    cb = fig.colorbar(sc, cax=cax)
    cb.set_label("lift", color=ink2)
    cb.outline.set_visible(False)
    a.set_title(f"(a) {len(rules)} reglas (minsup={minsup}, minconf={minconf})",
                loc="left", fontsize=7.5, color=ink)

    # (b) top 8 por lift
    top = rules[:8][::-1]
    labels = [f"{' + '.join(sorted(r['antecedent']))}\n→ {' + '.join(sorted(r['consequent']))}"
              for r in top]
    ypos = list(range(len(top)))
    b.barh(ypos, [r["lift"] for r in top], color=blue, height=0.62)
    b.set_yticks(ypos)
    b.set_yticklabels(labels, fontsize=6.3, linespacing=1.05)
    for y, r in zip(ypos, top):
        b.text(r["lift"] + 0.05, y, f"{r['lift']:.2f} (conf {r['confidence']:.2f})",
               va="center", fontsize=6.2, color=ink2)
    b.axvline(1, color=ink2, linewidth=0.8, linestyle=(0, (3, 2)))
    b.set_xlim(0, 4.9)
    b.set_xlabel("lift (1 = independencia)")
    b.grid(axis="x", color=grid, linewidth=0.6)
    b.set_axisbelow(True)
    for s_ in ("top", "right"):
        b.spines[s_].set_visible(False)
    b.set_title("(b) 8 reglas con mayor lift", loc="left", fontsize=7.5, color=ink)

    fig.savefig(f"{outdir}/fig_resultados.png", dpi=300, bbox_inches="tight")
    fig.savefig(f"{outdir}/fig_resultados.pdf", bbox_inches="tight")
    # versiones para pegar en el informe: fondo transparente, 600 dpi y vectorial
    fig.savefig(f"{outdir}/fig_resultados_hd.png", dpi=600, bbox_inches="tight", transparent=True)
    fig.savefig(f"{outdir}/fig_resultados.svg", bbox_inches="tight", transparent=True)
    plt.close(fig)


if __name__ == "__main__":
    main()
