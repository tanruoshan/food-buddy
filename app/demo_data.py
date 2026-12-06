"""Demo items for the interface, used only while the lab's all_recipe.csv cannot be loaded (GitLab pending).

All recipes except the first are INVENTED test items with rough, made-up nutrition values (per 100 g, as in the lab
table). The Cheddar Broccoli Casserole values are from Bernd's slides (ws_2026_4.pdf). The offers are INVENTED too:
generic store names, no real prices. Replace both with the lab data and a hand-made offer snapshot later (D-006).
"""

# (recipe_id, title, minutes, kcal, protein, carbohydrates, fat, ingredients)
RECIPES = [
    ("demo://cheddar-broccoli-casserole", "Cheddar Broccoli Casserole", 40, 97, 3.16, 6.38, 6.94,
     ["broccoli", "cheddar cheese", "milk", "butter", "onion"]),
    ("demo://tomato-pasta", "Quick Tomato Pasta", 20, 150, 5.0, 26.0, 3.0,
     ["pasta", "canned tomatoes", "garlic", "olive oil", "basil"]),
    ("demo://veggie-omelette", "Vegetable Omelette", 15, 140, 9.5, 3.0, 10.0,
     ["eggs", "bell pepper", "onion", "cheddar cheese", "butter"]),
    ("demo://lentil-curry", "Red Lentil Curry", 35, 120, 6.5, 16.0, 3.5,
     ["red lentils", "coconut milk", "onion", "garlic", "curry powder", "canned tomatoes"]),
    ("demo://chicken-stir-fry", "Chicken and Vegetable Stir-Fry", 25, 130, 12.0, 8.0, 5.5,
     ["chicken breast", "bell pepper", "broccoli", "soy sauce", "garlic", "rice"]),
    ("demo://peanut-noodles", "Peanut Noodles", 20, 210, 7.0, 27.0, 8.5,
     ["noodles", "peanut butter", "soy sauce", "garlic", "cucumber"]),
    ("demo://potato-soup", "Creamy Potato Soup", 45, 80, 2.0, 11.0, 3.0,
     ["potatoes", "onion", "milk", "butter", "vegetable stock"]),
    ("demo://greek-salad", "Greek Salad", 10, 95, 3.5, 4.0, 7.5,
     ["cucumber", "tomatoes", "feta cheese", "olive oil", "onion"]),
    ("demo://chili-sin-carne", "Bean Chili", 40, 105, 5.5, 14.0, 2.5,
     ["kidney beans", "canned tomatoes", "onion", "bell pepper", "chili powder", "garlic"]),
    ("demo://salmon-rice", "Baked Salmon with Rice", 30, 165, 11.0, 15.0, 6.5,
     ["salmon", "rice", "lemon", "olive oil", "broccoli"]),
    ("demo://pancakes", "Pancakes", 20, 230, 6.5, 30.0, 9.0,
     ["flour", "eggs", "milk", "butter", "sugar"]),
    ("demo://spinach-gnocchi", "Spinach Gnocchi", 20, 155, 5.0, 24.0, 4.5,
     ["gnocchi", "spinach", "garlic", "parmesan", "butter"]),
    ("demo://shakshuka", "Shakshuka", 30, 95, 6.0, 6.0, 5.5,
     ["eggs", "canned tomatoes", "bell pepper", "onion", "paprika"]),
    ("demo://chicken-wrap", "Chicken Wrap", 15, 185, 12.5, 18.0, 7.0,
     ["tortillas", "chicken breast", "lettuce", "tomatoes", "yogurt"]),
    ("demo://mushroom-risotto", "Mushroom Risotto", 45, 135, 4.0, 20.0, 4.5,
     ["rice", "mushrooms", "onion", "parmesan", "vegetable stock", "butter"]),
    ("demo://tuna-salad", "Tuna Bean Salad", 10, 115, 10.0, 7.5, 5.0,
     ["canned tuna", "kidney beans", "onion", "olive oil", "lemon"]),
]

# (store, ingredient, product, price_eur) — invented
OFFERS = [
    ("Demo Store A", "red lentils", "Red lentils 500 g", 1.29),
    ("Demo Store A", "canned tomatoes", "Chopped tomatoes 400 g", 0.59),
    ("Demo Store B", "mushrooms", "Brown mushrooms 250 g", 1.11),
    ("Demo Store B", "salmon", "Salmon fillet 250 g", 3.99),
    ("Demo Store B", "eggs", "Eggs, 10 pack", 2.19),
    ("Demo Store A", "coconut milk", "Coconut milk 400 ml", 1.19),
]
