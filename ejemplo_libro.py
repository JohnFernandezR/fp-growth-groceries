"""
Reproduce el ejemplo de la Fig. 4.24 del libro (10 transacciones, 5 ítems):
imprime el FP-tree, las rutas de prefijo y el árbol condicional de 'e', y
genera docs/fptree_ejemplo.dot (+ .png si Graphviz está instalado).

Uso:  python ejemplo_libro.py
"""

import os
import shutil
import subprocess

from fp_growth import FPTree, build_fp_tree, fmt, fp_growth

TRANSACCIONES = [list(t) for t in
                 ["ab", "bcd", "acde", "ade", "abc", "abcd", "a", "abc", "abd", "bce"]]


def imprimir(nodo, nivel=0):
    for h in nodo.children.values():
        print("   " * nivel + f"└ {h.item}:{h.count}")
        imprimir(h, nivel + 1)


def a_dot(tree: FPTree, path: str, enlaces=("e",)) -> None:
    lines = ["digraph FP {", "  rankdir=TB; nodesep=0.25; ranksep=0.35;",
             '  node [shape=ellipse, fontname="Helvetica", fontsize=11, style=filled, '
             'fillcolor="#d6e6fa", color="#257de0", penwidth=1.2];',
             '  edge [color="#666666", arrowsize=0.6];',
             '  n0 [label="null", fillcolor="white", color="#666666"];']
    ids = {id(tree.root): "n0"}
    stack = [tree.root]
    k = 0
    while stack:
        nodo = stack.pop()
        for h in nodo.children.values():
            k += 1
            ids[id(h)] = f"n{k}"
            lines.append(f'  n{k} [label="{h.item}:{h.count}"];')
            lines.append(f"  {ids[id(nodo)]} -> n{k};")
            stack.append(h)
    # punteros de la tabla de cabecera (líneas punteadas entre nodos del mismo ítem)
    for item in enlaces:  # solo se dibuja el enlace de 'e' para no saturar la figura
        nodos = list(tree.nodes_of(item))
        for x, y in zip(nodos, nodos[1:]):
            lines.append(f'  {ids[id(x)]} -> {ids[id(y)]} [style=dashed, color="#ec4647", '
                         f"constraint=false, arrowsize=0.5];")
    lines.append("}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


if __name__ == "__main__":
    os.makedirs("docs", exist_ok=True)
    tree, counts, rank = build_fp_tree(TRANSACCIONES, min_count=1)
    print("Soportes:", counts, "\nFP-tree (Fig. 4.24 iv):")
    imprimir(tree.root)
    print(f"Nodos: {tree.n_nodes}")

    print("\nRutas de prefijo de e (Fig. 4.27a):")
    for ruta, c in tree.prefix_paths("e"):
        print("  ", ruta, c)

    frecuentes, _ = fp_growth(TRANSACCIONES, 0.2)
    print("\nItemsets frecuentes (minsup = 2 transacciones):")
    for s, c in sorted(frecuentes.items(), key=lambda kv: (len(kv[0]), sorted(kv[0]))):
        print(f"  {fmt(s)}: {c}")

    a_dot(tree, "docs/fptree_ejemplo.dot")
    if shutil.which("dot"):
        subprocess.run(["dot", "-Tpng", "-Gdpi=250", "docs/fptree_ejemplo.dot",
                        "-o", "docs/fptree_ejemplo.png"], check=True)
        print("\nGenerado docs/fptree_ejemplo.png")
