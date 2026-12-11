---
name: recipe-scaling
description: Scale a recipe up or down to a new number of servings and convert ingredient amounts between metric and US units. Use when someone asks to make a recipe for more or fewer people, or in grams instead of cups.
allowed-tools: calculate convert_units
---

# Recipe scaling

## Steps

1. Work out the factor with `calculate`: `new_servings / original_servings`.
2. For each ingredient, call `calculate` with `amount * factor`.
3. If the user wants other units, call `convert_units` on the scaled amount.
   - Volume to volume (cup to ml) and mass to mass (oz to g) convert directly.
   - Volume to mass (cup of flour to grams) depends on the ingredient. Read
     `references/densities.md` and use its grams-per-cup figure with `calculate`.
4. Round for the kitchen, not for the calculator:
   - grams: nearest 5 g above 50 g, otherwise nearest 1 g
   - cups and spoons: nearest 1/4
   - eggs: round to a whole egg and say so if the exact figure was far off
5. Oven temperatures do not scale. Only convert them (`f` to `c`) if asked.

Return the scaled ingredient list in the original order, one line each.
