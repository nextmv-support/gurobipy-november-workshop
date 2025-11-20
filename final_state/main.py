#!/usr/bin/env python3.11

# Copyright 2025, Gurobi Optimization, LLC

# Solve the classic diet model, showing how to add constraints
# to an existing model.

import json

import gurobipy as gp
import nextmv
import pandas as pd
import plotly.express as px
from gurobipy import GRB
from nextmv import cloud

# Nutrition guidelines, based on
# USDA Dietary Guidelines for Americans, 2005
# http://www.health.gov/DietaryGuidelines/dga2005/

# MODIFIED - load manifest and extract options to use in the execution
manifest = cloud.Manifest.from_yaml(".")
options = manifest.extract_options()


# Load data from JSON file
with open("inputs/diet_data.json", "r") as f:
    data = json.load(f)

## MODIFIED - override max sodium and min protein from the options
data["categories"]["sodium"]["max"] = options.max_sodium
data["categories"]["protein"]["min"] = options.min_protein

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

# MODIFIED - write statistics to statistics.json
statistics_file = "statistics.json"
with open(statistics_file, "w") as stats_f:
    statistics = nextmv.Statistics(
        result=nextmv.ResultStatistics(
            duration=statistics["duration"],
            value=statistics["value"],
            custom={
                "nvars": statistics["nvars"],
                "ncons": statistics["ncons"],
            },
        ),
    )
    stats_f.write(json.dumps({"statistics": statistics.to_dict()}))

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

# MODIFIED - write plot to assets.json
assets_file = "assets.json"
assets = [
    nextmv.Asset(
        name="Diet Results",
        content_type="json",
        visual=nextmv.Visual(
            visual_schema=nextmv.VisualSchema.PLOTLY,
            visual_type="custom-tab",
            label="Food Selection",
        ),
        content=[json.loads(fig.to_json())],
    )
]

with open(assets_file, "w") as assets_f:
    assets_dict = {"assets": [asset.to_dict() for asset in assets]}
    assets_f.write(json.dumps(assets_dict, indent=2))
print(f"Assets written to {assets_file}")
