"""
Validación de la implementación de FP-Growth.

  1. Ejemplo del libro (Fig. 4.24 / 4.27): estructura del FP-tree y los
     conjuntos frecuentes con sufijo 'e' (minsup = 2 transacciones).
  2. Comparación contra enumeración por fuerza bruta en datos sintéticos.
  3. Comparación contra mlxtend (solo si está instalado) en Groceries:
     mismos conjuntos de ítems, mismos soportes y mismo número de reglas.

Uso:  python validate.py
"""

import itertools
import random
import sys

from fp_growth import (build_fp_tree, fp_growth, fmt, generate_rules,
                       load_transactions, min_count_from_support)

# Conjunto de datos de la Figura 4.24 del libro (TID 1..10)
BOOK = [
    "ab", "bcd", "acde", "ade", "abc", "abcd", "a", "abc", "abd", "bce",
]
BOOK = [list(t) for t in BOOK]

ok_all = True


def check(name, cond):
    global ok_all
    ok_all &= bool(cond)
    print(f"[{'OK' if cond else 'FALLA'}] {name}")


# ---------------------------------------------------------------- 1. libro
tree, counts, rank = build_fp_tree(BOOK, min_count=1)
check("Soportes de ítems: a=8, b=7, c=6, d=5, e=3",
      counts == {"a": 8, "b": 7, "c": 6, "d": 5, "e": 3})
check("Raíz: hijos a:8 y b:2 (Fig. 4.24 iv)",
      {k: v.count for k, v in tree.root.children.items()} == {"a": 8, "b": 2})
check("Rama a→b: conteo 5 (Fig. 4.24 iv)", tree.root.children["a"].children["b"].count == 5)
check("Nodos del FP-tree = 14 (vs 29 ocurrencias de ítems sin compartir prefijos)",
      tree.n_nodes == 14 and sum(len(t) for t in BOOK) == 29)

book_freq, _ = fp_growth(BOOK, min_support=0.2)  # 0.2 * 10 = 2 transacciones
ending_e = {fmt(s): c for s, c in book_freq.items() if "e" in s}
expected_e = {"{e}": 3, "{d, e}": 2, "{a, d, e}": 2, "{c, e}": 2, "{a, e}": 2}
check("Itemsets con sufijo e (Fig. 4.27 / p. 256): {e},{d,e},{a,d,e},{c,e},{a,e}",
      ending_e == expected_e)


# ----------------------------------------------------- 2. fuerza bruta
def brute_force(transactions, min_count):
    items = sorted({i for t in transactions for i in t})
    sets = [set(t) for t in transactions]
    out = {}
    for k in range(1, len(items) + 1):
        found = False
        for combo in itertools.combinations(items, k):
            c = sum(1 for s in sets if s.issuperset(combo))
            if c >= min_count:
                out[frozenset(combo)] = c
                found = True
        if not found:
            break
    return out


random.seed(42)
all_equal = True
for trial in range(30):
    n_items = random.randint(4, 9)
    pool = [f"i{k}" for k in range(n_items)]
    data = [random.sample(pool, random.randint(1, n_items)) for _ in range(random.randint(8, 40))]
    msup = random.choice([0.1, 0.15, 0.25, 0.4])
    mc = min_count_from_support(msup, len(data))
    a, _ = fp_growth(data, msup)
    b = brute_force(data, mc)
    all_equal &= (a == b)
check("30 conjuntos sintéticos aleatorios: FP-Growth == fuerza bruta (itemsets y soportes)", all_equal)

# reglas: comparar con cálculo directo de confianza sobre los datos
data = [random.sample([f"i{k}" for k in range(6)], random.randint(1, 6)) for _ in range(60)]
freq, _ = fp_growth(data, 0.1)
rules = generate_rules(freq, len(data), 0.5)
sets = [set(t) for t in data]
direct = 0
for f in freq:
    for k in range(1, len(f)):
        for x in itertools.combinations(sorted(f), k):
            x = frozenset(x)
            sx = sum(1 for s in sets if x <= s)
            if freq[f] / sx >= 0.5 - 1e-12:
                direct += 1
check(f"Reglas con poda por confianza == enumeración exhaustiva ({len(rules)} reglas)",
      len(rules) == direct)

# ------------------------------------------------------ 3. mlxtend
try:
    import pandas as pd
    from mlxtend.frequent_patterns import association_rules, fpgrowth as mlx_fpgrowth
    from mlxtend.preprocessing import TransactionEncoder

    tx = load_transactions("data/groceries.csv")
    te = TransactionEncoder()
    df = pd.DataFrame(te.fit(tx).transform(tx), columns=te.columns_)
    for msup, mconf in [(0.02, 0.3), (0.01, 0.3)]:
        mine, _ = fp_growth(tx, msup)
        ref = mlx_fpgrowth(df, min_support=msup, use_colnames=True)
        ref_d = {frozenset(s): round(sup * len(tx)) for s, sup in zip(ref["itemsets"], ref["support"])}
        check(f"Groceries minsup={msup}: {len(mine)} itemsets idénticos a mlxtend (con soportes)",
              mine == ref_d)
        r_mine = generate_rules(mine, len(tx), mconf)
        r_ref = association_rules(ref, metric="confidence", min_threshold=mconf)
        check(f"Groceries minsup={msup}, minconf={mconf}: {len(r_mine)} reglas == mlxtend ({len(r_ref)})",
              len(r_mine) == len(r_ref))
except ImportError:
    print("[--] mlxtend/pandas no instalados: se omite la comparación externa "
          "(pip install -r requirements-dev.txt)")

print("\nRESULTADO GLOBAL:", "TODO CORRECTO" if ok_all else "HAY FALLAS")
sys.exit(0 if ok_all else 1)
