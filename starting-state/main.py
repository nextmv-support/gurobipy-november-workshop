#!/usr/bin/env python3.11

# Copyright 2025, Gurobi Optimization, LLC

# Solve the classic diet model, showing how to add constraints
# to an existing model.

import json

import gurobipy as gp
import pandas as pd
import plotly.express as px
from gurobipy import GRB

# Nutrition guidelines, based on
# USDA Dietary Guidelines for Americans, 2005
# http://www.health.gov/DietaryGuidelines/dga2005/

# Load data from JSON file
with open("inputs/diet_data.json", "r") as f:
    data = json.load(f)

# Extract categories and nutrition limits
categories = list(data["categories"].keys())
minNutrition = {}
maxNutrition = {}

for category in categories:
    minNutrition[category] = data["categories"][category]["min"]
    max_val = data["categories"][category]["max"]
    maxNutrition[category] = GRB.INFINITY if max_val is None else max_val

# Extract foods and costs
foods = list(data["foods"].keys())
cost = {}
for food in foods:
    cost[food] = data["foods"][food]["cost"]

# Extract nutrition values
nutritionValues = {}
for food in foods:
    for category in categories:
        nutritionValues[(food, category)] = data["foods"][food]["nutrition"][category]

# Model
m = gp.Model("diet")

# Create decision variables for the foods to buy
buy = m.addVars(foods, name="buy")


# The objective is to minimize the costs
m.setObjective(buy.prod(cost), GRB.MINIMIZE)


# Nutrition constraints
m.addConstrs(
    (
        gp.quicksum(nutritionValues[f, c] * buy[f] for f in foods)
        == [minNutrition[c], maxNutrition[c]]
        for c in categories
    ),
    "_",
)


def printSolution(filename="solution.txt", append=False):
    mode = "a" if append else "w"
    with open(filename, mode) as f:
        if m.status == GRB.OPTIMAL:
            result = f"\nCost: {m.ObjVal:g}\n"
            result += "\nBuy:\n"
            for food in foods:
                if buy[food].X > 0.0001:
                    result += f"{food} {buy[food].X:g}\n"

            # Print to console
            print(result.strip())
            # Write to file
            f.write(result)
        else:
            message = "No solution\n"
            print("No solution")
            f.write(message)


m.addConstr(buy.sum(["milk", "ice cream"]) <= 10, "limit_dairy")

# Solve
m.optimize()
printSolution("solution.txt", append=True)

# Print KPIs
statistics = {
    "duration": m.Runtime,
    "value": m.ObjVal,
    "nvars": m.NumVars,
    "ncons": m.NumConstrs,
}

# print statistics to console
print("\nStatistics:")
for k, v in statistics.items():
    print(f"{k}: {v}")


# Produce a visualization of solution
diet_data = {
    "Food": [],
    "Amount": [],
}
for food in foods:
    if buy[food].X > 0.0001:
        diet_data["Food"].append(food)
        diet_data["Amount"].append(buy[food].X)
df = pd.DataFrame(diet_data)
fig = px.pie(df, names="Food", values="Amount", title="Diet Composition")
fig.write_image("diet_composition.png")
