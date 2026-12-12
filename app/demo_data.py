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

# Short preparation steps for the demo recipes, INVENTED by Claude (11 Dec 2026) so the app can show a recipe after
# "Cook this". Not tested in a kitchen; quantities left out on purpose. The lab data brings its own
# `preperation_steps`, which replace these.
STEPS = {
    "demo://cheddar-broccoli-casserole": ["Heat the oven to 180 °C.", "Cook the broccoli for 3 minutes and drain.",
        "Soften the onion in butter, add milk and most of the cheddar, stir until melted.",
        "Mix with the broccoli in a baking dish, top with the rest of the cheese.", "Bake for 25 minutes until golden."],
    "demo://tomato-pasta": ["Cook the pasta in salted water.", "Fry the garlic gently in olive oil for 1 minute.",
        "Add the canned tomatoes and simmer for 10 minutes; season.", "Toss with the pasta and torn basil."],
    "demo://veggie-omelette": ["Chop the bell pepper and onion; soften them in butter for 4 minutes.",
        "Beat the eggs with a pinch of salt and pour over the vegetables.",
        "Scatter the cheddar on top, cook on low heat until set, fold and serve."],
    "demo://lentil-curry": ["Soften the onion and garlic in a little oil.", "Stir in the curry powder for 30 seconds.",
        "Add the red lentils, canned tomatoes and coconut milk; simmer for 20 minutes, stirring now and then.",
        "Season and serve."],
    "demo://chicken-stir-fry": ["Cook the rice.", "Slice the chicken and fry it in a hot pan until cooked through.",
        "Add the bell pepper, broccoli and garlic; stir-fry for 4 minutes.", "Add soy sauce, toss and serve on the rice."],
    "demo://peanut-noodles": ["Cook the noodles and rinse them in cold water.",
        "Whisk peanut butter, soy sauce, grated garlic and a splash of warm water into a sauce.",
        "Toss the noodles in the sauce and top with sliced cucumber."],
    "demo://potato-soup": ["Soften the onion in butter.", "Add the diced potatoes and stock; simmer for 20 minutes.",
        "Blend until smooth, stir in the milk, warm through and season."],
    "demo://greek-salad": ["Chop the cucumber, tomatoes and onion.", "Add the feta in chunks.",
        "Dress with olive oil, salt and pepper."],
    "demo://chili-sin-carne": ["Soften the onion, garlic and bell pepper in a little oil.",
        "Stir in the chili powder, then add the canned tomatoes and drained kidney beans.",
        "Simmer for 25 minutes until thick; season and serve."],
    "demo://salmon-rice": ["Heat the oven to 200 °C and cook the rice.",
        "Put the salmon on a tray with olive oil, salt and lemon slices; bake for 12–15 minutes.",
        "Steam the broccoli for 4 minutes and serve everything together."],
    "demo://pancakes": ["Whisk the flour, sugar, eggs and milk into a smooth batter; rest 5 minutes.",
        "Melt a little butter in a pan and cook ladles of batter until bubbles appear, then flip.",
        "Serve warm with your favourite topping."],
    "demo://spinach-gnocchi": ["Cook the gnocchi until they float; drain.",
        "Melt butter with garlic, add the spinach and let it wilt.", "Toss in the gnocchi and finish with parmesan."],
    "demo://shakshuka": ["Soften the onion and bell pepper in a pan for 5 minutes.",
        "Stir in the paprika, add the canned tomatoes and simmer for 10 minutes.",
        "Make small wells, crack in the eggs, cover and cook for 6–8 minutes until the whites set."],
    "demo://chicken-wrap": ["Slice the chicken breast and fry until cooked through; season.",
        "Warm the tortillas.", "Fill with lettuce, sliced tomatoes, the chicken and a spoon of yogurt; roll up."],
    "demo://mushroom-risotto": ["Soften the onion in butter, add the sliced mushrooms and cook for 5 minutes.",
        "Stir in the rice for 1 minute.", "Add hot stock a ladle at a time, stirring, for about 20 minutes.",
        "Finish with parmesan and a knob of butter."],
    "demo://tuna-salad": ["Drain the tuna and kidney beans.", "Slice the onion thinly.",
        "Mix everything with olive oil and lemon juice; season."],
}
