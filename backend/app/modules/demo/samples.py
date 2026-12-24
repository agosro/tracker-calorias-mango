"""Los datos de ejemplo con los que arranca un invitado. Valores cada 100 g."""

# nombre, kcal, proteínas, carbohidratos, grasas, gramos por unidad
FOODS = [
    ("huevo", 143, 12.6, 0.7, 9.5, 50),
    ("banana", 89, 1.1, 22.8, 0.3, 118),
    ("avena", 379, 13.2, 67.7, 6.5, None),
    ("pechuga de pollo cocida", 165, 31, 0, 3.6, None),
    ("arroz cocido", 130, 2.7, 28.2, 0.3, None),
    ("tomate", 18, 0.9, 3.9, 0.2, 120),
    ("yogur griego natural", 62, 9, 4, 1.2, 190),
    ("frutilla", 32, 0.7, 7.7, 0.3, 12),
    ("semillas de chía", 486, 16.5, 42, 30.7, None),
    ("gelatina de frambuesa", 8, 1.6, 0.2, 0, None),
]

# comida, alimento, gramos, cómo se muestra la cantidad
TODAY = [
    ("breakfast", "huevo", 100, "2 unidades"),
    ("breakfast", "banana", 118, "1 unidad"),
    ("breakfast", "avena", 40, None),
    ("lunch", "pechuga de pollo cocida", 150, None),
    ("lunch", "arroz cocido", 180, None),
    ("lunch", "tomate", 120, "1 unidad"),
    ("merienda", "yogur griego natural", 190, "1 unidad"),
]

# nombre, categoría, porciones, ingredientes con sus gramos
RECIPES = [
    (
        "Gelatina de frambuesa con chía",
        "postres",
        4,
        [("gelatina de frambuesa", 500), ("semillas de chía", 30), ("frutilla", 100)],
    ),
    (
        "Porridge de avena y banana",
        "desayunos",
        1,
        [("avena", 50), ("banana", 100), ("yogur griego natural", 120)],
    ),
    (
        "Arroz con pollo",
        "",
        3,
        [("arroz cocido", 300), ("pechuga de pollo cocida", 300), ("tomate", 150)],
    ),
]
