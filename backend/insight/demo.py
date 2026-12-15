"""Deterministic synthetic sources shared by the app and reproducibility scripts."""
from datetime import date, timedelta
from random import Random

import polars as pl

SEED = 42017


def sources():
    rng = Random(SEED)
    products = [
        ("Aurora", "Eletrônicos", 289), ("Prisma", "Eletrônicos", 149),
        ("Atlas", "Casa e Design", 129), ("Lume", "Casa e Design", 74),
        ("Forma", "Moda", 98), ("Íris", "Moda", 115),
        ("Vértice", "Esportes", 135), ("Trilha", "Esportes", 119),
    ]
    regions = ("Sudeste", "Sul", "Nordeste", "Centro-Oeste", "Norte")
    retail = []
    for month, count in enumerate([150, 162, 174, 168, 206, 192, 204, 229, 214, 250, 312, 339], 1):
        for _ in range(count):
            product, category, base_price = rng.choice(products)
            quantity = rng.randint(1, 6)
            price = round(base_price * rng.uniform(.85, 1.19), 2)
            discount = rng.choice([0, 0, .05, .1, .15])
            retail.append({
                "order_id": f"V{len(retail)+1:05}", "date": date(2025, month, rng.randint(1, 28)),
                "product": product, "category": category, "customer_id": f"C{rng.randint(1, 325):04}",
                "region": rng.choices(regions, [36, 24, 18, 14, 8])[0], "quantity": quantity,
                "unit_price": price, "discount": discount, "cost": round(price * .63, 2),
                "channel": rng.choice(["Loja física", "E-commerce", "Marketplace"]),
                "revenue": round(quantity * price * (1 - discount), 2),
            })
    for index in (11, 53, 489, 991):
        retail[index]["region"] = None
    retail.extend([retail[112].copy(), retail[709].copy()])
    operations = []
    for i in range(720):
        process = ("Inspeção", "Embalagem", "Envio")[i % 3]
        duration = round(rng.gauss(26 + 8 * (i % 3), 4), 2)
        operations.append({
            "run_id": i + 1, "date": date(2025, 1, 1) + timedelta(days=i // 4),
            "unit": f"Unidade {i % 4 + 1}", "process": process,
            "duration_minutes": 230.0 if i in (28, 173, 311) else duration,
            "units_processed": rng.randrange(36, 175), "cost": rng.randrange(55, 320),
            "defects": rng.randrange(0, 8), "quality": None if i % 89 == 0 else rng.choice(["OK", "Revisar", "OK"]),
        })
    operations.append(operations[17].copy())
    customers = [{"customer_id": n, "customer": f"Cliente {n:03}", "region": regions[n % 5]} for n in range(1, 91)]
    suppliers = [{"supplier_id": n, "supplier": f"Fornecedor {n:02}"} for n in range(1, 5)]
    product_rows = [
        {"product_id": n, "product": p, "category": c, "unit_price": v, "supplier_id": (n-1)//2+1}
        for n, (p, c, v) in enumerate(products, 1)
    ]
    orders = [
        {"order_id": n, "customer_id": rng.randrange(1, 91), "date": date(2025, 1, 1) + timedelta(days=n//2)}
        for n in range(1, 261)
    ]
    items = [
        {"order_id": n, "product_id": product, "quantity": rng.randrange(1, 5),
         "unit_price": product_rows[product-1]["unit_price"]}
        for n in range(1, 261) for product in rng.sample(range(1, 9), rng.randrange(1, 5))
    ]
    totals = {}
    for item in items:
        order_id = item["order_id"]
        totals[order_id] = totals.get(order_id, 0) + item["quantity"] * item["unit_price"]
    payments = [{"order_id": n, "amount": totals[n], "method": rng.choice(["Pix", "Cartão", "Boleto"])} for n in totals]
    return {key: pl.DataFrame(rows) for key, rows in {
        "retail_sales": retail, "operations": operations, "customers": customers,
        "products": product_rows, "orders": orders, "order_items": items,
        "payments": payments, "suppliers": suppliers,
    }.items()}


RELATIONSHIPS = [
    ["orders.customer_id", "customers.customer_id"],
    ["order_items.order_id", "orders.order_id"],
    ["order_items.product_id", "products.product_id"],
    ["payments.order_id", "orders.order_id"],
    ["products.supplier_id", "suppliers.supplier_id"],
]

LABELS = {
    "retail_sales": "Retail Analytics", "operations": "Operations Analytics",
    "customers": "Clientes", "products": "Produtos", "orders": "Pedidos",
    "order_items": "Itens de pedido", "payments": "Pagamentos", "suppliers": "Fornecedores",
}


def manifest(frames):
    return {
        "seed": SEED, "synthetic": True,
        "tables": {name: {"rows": frame.height, "schema": {k: str(v) for k, v in frame.schema.items()}}
                   for name, frame in frames.items()},
        "relationships": RELATIONSHIPS,
        "patterns": ["Crescimento no último trimestre do varejo", "Duração varia por processo operacional"],
        "anomalies": {"retail_null_regions": 4, "retail_duplicates": 2, "operations_duplicates": 1,
                      "operations_outlier_duration_minutes": 230, "operations_outliers_inserted": 3},
        "expected": {"retail_total_revenue": round(frames["retail_sales"]["revenue"].sum(), 2),
                     "relational_total_payments": frames["payments"]["amount"].sum()},
    }
