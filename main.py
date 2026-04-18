from fastapi import FastAPI, HTTPException, Query
import httpx

app = FastAPI(
    title="Food Nutrition API",
    description="Search foods and get detailed nutrition info from the USDA FoodData Central database.",
    version="1.0.0"
)

USDA_API_KEY = "AxU0FbU8nH8BgXjtIWYEhomHwqcyDmYKqO7CFL5h"
BASE_URL = "https://api.nal.usda.gov/fdc/v1"


@app.get("/search")
async def search_food(
    query: str = Query(..., description="Food name to search (e.g. 'apple', 'chicken breast')"),
    limit: int = Query(5, description="Number of results to return (max 10)", le=10)
):
    """Search for foods by name and return basic nutrition info."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/foods/search",
            params={
                "query": query,
                "pageSize": limit,
                "api_key": USDA_API_KEY,
                "dataType": "Foundation,SR Legacy"
            }
        )

    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Failed to fetch nutrition data")

    data = response.json()
    foods = data.get("foods", [])

    if not foods:
        raise HTTPException(status_code=404, detail=f"No foods found for: {query}")

    results = []
    for food in foods:
        nutrients = {n["nutrientName"]: n for n in food.get("foodNutrients", [])}

        results.append({
            "fdc_id": food.get("fdcId"),
            "name": food.get("description"),
            "brand": food.get("brandOwner", "Generic"),
            "calories": nutrients.get("Energy", {}).get("value", 0),
            "protein_g": nutrients.get("Protein", {}).get("value", 0),
            "carbs_g": nutrients.get("Carbohydrate, by difference", {}).get("value", 0),
            "fat_g": nutrients.get("Total lipid (fat)", {}).get("value", 0),
            "fiber_g": nutrients.get("Fiber, total dietary", {}).get("value", 0),
            "sugar_g": nutrients.get("Sugars, total including NLEA", {}).get("value", 0),
        })

    return {
        "query": query,
        "results": results
    }


@app.get("/nutrition/{fdc_id}")
async def get_nutrition(
    fdc_id: int,
):
    """Get full detailed nutrition info for a specific food by its FDC ID."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/food/{fdc_id}",
            params={"api_key": USDA_API_KEY}
        )

    if response.status_code == 404:
        raise HTTPException(status_code=404, detail=f"Food with ID {fdc_id} not found")

    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Failed to fetch nutrition data")

    food = response.json()
    nutrients = {}
    for n in food.get("foodNutrients", []):
        name = n.get("nutrient", {}).get("name")
        value = n.get("amount")
        unit = n.get("nutrient", {}).get("unitName")
        if name and value is not None:
            nutrients[name] = {"value": value, "unit": unit}

    return {
        "fdc_id": fdc_id,
        "name": food.get("description"),
        "category": food.get("foodCategory", {}).get("description", "Unknown"),
        "nutrients": nutrients
    }


@app.get("/calories")
async def get_calories(
    food: str = Query(..., description="Food name (e.g. 'banana', 'brown rice')"),
):
    """Quick calorie lookup for a food item."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/foods/search",
            params={
                "query": food,
                "pageSize": 1,
                "api_key": USDA_API_KEY,
                "dataType": "Foundation,SR Legacy"
            }
        )

    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Failed to fetch nutrition data")

    data = response.json()
    foods = data.get("foods", [])

    if not foods:
        raise HTTPException(status_code=404, detail=f"No food found for: {food}")

    top = foods[0]
    nutrients = {n["nutrientName"]: n for n in top.get("foodNutrients", [])}
    calories = nutrients.get("Energy", {}).get("value", 0)

    return {
        "food": top.get("description"),
        "calories_per_100g": calories,
        "source": "USDA FoodData Central"
    }