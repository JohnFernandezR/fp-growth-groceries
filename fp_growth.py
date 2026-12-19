"""
Implementación desde cero del algoritmo FP-Growth (Han, Pei y Yin, 2000)
siguiendo la exposición de Tan, Steinbach y Kumar, "Introduction to Data
Mining", Cap. 4, §4.6 (FP-Tree y generación de conjuntos de ítems
frecuentes) y §4.3 (generación de reglas, Algoritmos 4.2 y 4.3).

Solo usa la biblioteca estándar de Python.

Estructura:
    FPNode / FPTree      -> representación compacta de las transacciones
    fp_growth()          -> conjuntos de ítems frecuentes (divide y vencerás)
    generate_rules()     -> reglas de asociación (poda por confianza, Teo. 4.2)
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from math import ceil
from typing import Dict, FrozenSet, Iterable, List, Optional, Sequence, Tuple

Itemset = FrozenSet[str]


# --------------------------------------------------------------------------
# 1. Estructura de datos: FP-tree
# --------------------------------------------------------------------------
class FPNode:
    """Nodo del FP-tree: etiqueta de ítem + contador de transacciones."""

    __slots__ = ("item", "count", "parent", "children", "link")

    def __init__(self, item: Optional[str], count: int, parent: Optional["FPNode"]):
        self.item = item
        self.count = count
        self.parent = parent
        self.children: Dict[str, FPNode] = {}
        self.link: Optional[FPNode] = None  # puntero al siguiente nodo con el mismo ítem


class FPTree:
    """FP-tree con tabla de cabecera (header table) de punteros por ítem."""

    def __init__(self) -> None:
        self.root = FPNode(None, 0, None)  # nodo "null"
        self.header: Dict[str, FPNode] = {}  # ítem -> primer nodo de la lista enlazada
        self._tail: Dict[str, FPNode] = {}  # ítem -> último nodo (para enlazar en O(1))
        self.n_nodes = 0  # nodos sin contar la raíz

    def insert(self, items: Sequence[str], count: int = 1) -> None:
        """Mapea una transacción (ya filtrada y ordenada) a una ruta del árbol."""
        node = self.root
        for item in items:
            child = node.children.get(item)
            if child is None:
                child = FPNode(item, 0, node)
                node.children[item] = child
                self.n_nodes += 1
                if item in self._tail:
                    self._tail[item].link = child
                else:
                    self.header[item] = child
                self._tail[item] = child
            child.count += count
            node = child

    def nodes_of(self, item: str) -> Iterable[FPNode]:
        node = self.header.get(item)
        while node is not None:
            yield node
            node = node.link

    def item_count(self, item: str) -> int:
        """Conteo de soporte de `item` en este árbol (suma de sus nodos)."""
        return sum(n.count for n in self.nodes_of(item))

    def prefix_paths(self, item: str) -> List[Tuple[List[str], int]]:
        """Rutas de prefijo de `item`: (ítems desde la raíz hasta el padre, conteo del nodo)."""
        paths = []
        for node in self.nodes_of(item):
            path: List[str] = []
            p = node.parent
            while p is not None and p.item is not None:
                path.append(p.item)
                p = p.parent
            path.reverse()
            paths.append((path, node.count))
        return paths


# --------------------------------------------------------------------------
# 2. Generación de conjuntos de ítems frecuentes
# --------------------------------------------------------------------------
def min_count_from_support(min_support: float, n_transactions: int) -> int:
    """Umbral absoluto: ceil(minsup * N). Un conjunto es frecuente si σ(X) >= este valor."""
    return max(1, ceil(min_support * n_transactions - 1e-12))


def build_fp_tree(
    transactions: Sequence[Iterable[str]], min_count: int
) -> Tuple[FPTree, Dict[str, int], Dict[str, int]]:
    """
    Construcción del FP-tree en dos pasadas (libro, §4.6.1):
      Pasada 1: conteo de cada ítem; se descartan los no frecuentes y se fija un
                orden global de soporte decreciente (desempate alfabético).
      Pasada 2: cada transacción se filtra, se ordena y se inserta como ruta.
    Devuelve (árbol, conteos de ítems frecuentes, rango de cada ítem).
    """
    counts = Counter()
    for t in transactions:
        counts.update(set(t))
    freq_counts = {i: c for i, c in counts.items() if c >= min_count}
    ordered = sorted(freq_counts, key=lambda i: (-freq_counts[i], i))
    rank = {item: r for r, item in enumerate(ordered)}

    tree = FPTree()
    for t in transactions:
        filtered = sorted({i for i in t if i in rank}, key=rank.__getitem__)
        if filtered:
            tree.insert(filtered)
    return tree, freq_counts, rank


def _mine(
    tree: FPTree,
    rank: Dict[str, int],
    suffix: Itemset,
    min_count: int,
    result: Dict[Itemset, int],
    stats: Dict[str, int],
) -> None:
    """
    Recorrido ascendente (bottom-up) del árbol: de menor a mayor soporte.
    Para cada ítem i del árbol:
      1. {i} ∪ sufijo es frecuente: su soporte es la suma de los conteos de los nodos i.
      2. Se reúnen las rutas de prefijo de i.
      3. Se construye el FP-tree condicional: se recalculan los conteos a lo largo
         de las rutas (solo cuentan transacciones que contienen i), se elimina i y
         se descartan los ítems que dejan de ser frecuentes.
      4. Recursión sobre el árbol condicional con sufijo ampliado.
    """
    for item in sorted(tree.header, key=lambda i: -rank[i]):
        support = tree.item_count(item)
        new_suffix = suffix | {item}
        result[new_suffix] = support

        paths = tree.prefix_paths(item)
        cond_counts: Counter = Counter()
        for path, cnt in paths:
            for p in path:
                cond_counts[p] += cnt
        keep = {p for p, c in cond_counts.items() if c >= min_count}
        if not keep:
            continue

        cond_tree = FPTree()
        for path, cnt in paths:
            filtered = [p for p in path if p in keep]  # conserva el orden global
            if filtered:
                cond_tree.insert(filtered, cnt)
        stats["conditional_trees"] += 1
        _mine(cond_tree, rank, new_suffix, min_count, result, stats)


def fp_growth(
    transactions: Sequence[Iterable[str]], min_support: float
) -> Tuple[Dict[Itemset, int], Dict[str, int]]:
    """
    Devuelve (itemsets frecuentes {frozenset: σ(X)}, estadísticas de ejecución).
    `min_support` es una fracción en (0, 1].
    """
    n = len(transactions)
    min_count = min_count_from_support(min_support, n)
    tree, freq_counts, rank = build_fp_tree(transactions, min_count)

    stats = {
        "n_transactions": n,
        "min_count": min_count,
        "n_frequent_items": len(freq_counts),
        "tree_nodes": tree.n_nodes,
        "item_occurrences": sum(
            1 for t in transactions for i in set(t) if i in rank
        ),  # nodos que tendría un "árbol" sin compartir prefijos
        "conditional_trees": 0,
    }
    result: Dict[Itemset, int] = {}
    _mine(tree, rank, frozenset(), min_count, result, stats)
    stats["n_itemsets"] = len(result)
    return result, stats


# --------------------------------------------------------------------------
# 3. Generación de reglas de asociación (libro, §4.3, Algoritmos 4.2 y 4.3)
# --------------------------------------------------------------------------
def _candidate_gen(consequents: List[Itemset]) -> List[Itemset]:
    """Une consecuentes de tamaño m que comparten m-1 ítems (apriori-gen)."""
    m = len(consequents[0])
    out = set()
    for a, b in combinations(consequents, 2):
        u = a | b
        if len(u) == m + 1:
            out.add(u)
    return list(out)


def generate_rules(
    frequent: Dict[Itemset, int], n_transactions: int, min_confidence: float
) -> List[dict]:
    """
    Para cada k-itemset frecuente f (k >= 2) se parte f en X -> f - X.
    Se parte con consecuentes de 1 ítem y se crecen nivel a nivel; por el
    Teorema 4.2, si X -> f-X no cumple minconf, tampoco lo hace ningún X' ⊂ X,
    de modo que su consecuente se descarta y no se amplía.

    Métricas (libro, ecs. 4.1, 4.2 y 4.5):
        soporte   s(X→Y) = σ(X∪Y) / N
        confianza c(X→Y) = σ(X∪Y) / σ(X)
        lift      I(X,Y) = c(X→Y) / s(Y)
    No requiere releer los datos: σ de todo subconjunto de un conjunto
    frecuente ya está en `frequent` (propiedad antimonótona del soporte).
    """
    rules: List[dict] = []
    for f, sigma_f in frequent.items():
        if len(f) < 2:
            continue

        def evaluate(consequent: Itemset) -> Optional[dict]:
            antecedent = f - consequent
            conf = sigma_f / frequent[antecedent]
            if conf + 1e-12 < min_confidence:
                return None
            return {
                "antecedent": antecedent,
                "consequent": consequent,
                "support": sigma_f / n_transactions,
                "confidence": conf,
                "lift": conf / (frequent[consequent] / n_transactions),
                "count": sigma_f,
            }

        level: List[Itemset] = []
        for i in f:
            h = frozenset([i])
            r = evaluate(h)
            if r is not None:
                rules.append(r)
                level.append(h)

        while level and len(level[0]) + 1 < len(f):
            candidates = _candidate_gen(level)
            alive = set(level)
            # candidate-prune: todos los subconjuntos de tamaño m deben haber sobrevivido
            candidates = [
                c for c in candidates if all((c - {x}) in alive for x in c)
            ]
            level = []
            for h in candidates:
                r = evaluate(h)
                if r is not None:
                    rules.append(r)
                    level.append(h)

    rules.sort(
        key=lambda r: (-r["lift"], -r["confidence"], -r["support"],
                       sorted(r["antecedent"]), sorted(r["consequent"]))
    )
    return rules


# --------------------------------------------------------------------------
# 4. Utilidades de entrada
# --------------------------------------------------------------------------
def load_transactions(path: str) -> List[List[str]]:
    """Una transacción por línea; ítems separados por coma. Limpia espacios y duplicados."""
    transactions = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            items = sorted({x.strip().lower() for x in line.strip().split(",") if x.strip()})
            if items:
                transactions.append(items)
    return transactions


def fmt(itemset: Iterable[str]) -> str:
    return "{" + ", ".join(sorted(itemset)) + "}"
