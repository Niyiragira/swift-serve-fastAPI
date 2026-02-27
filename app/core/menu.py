MENU = {
  "burgers": [
    {"name": "Classic Burger", "description": "Beef patty, lettuce, tomato, onion", "price": 12.99},
    {"name": "Veggie Burger", "description": "Plant-based patty, avocado, sprouts", "price": 11.99},
    {"name": "Chicken Burger", "description": "Grilled chicken, lettuce, mayo", "price": 10.99},
  ],
  "pizzas": [
    {"name": "Margherita", "description": "Fresh mozzarella, tomato sauce, basil", "price": 14.99},
    {"name": "Pepperoni", "description": "Pepperoni, mozzarella, tomato sauce", "price": 16.99},
    {"name": "Vegetarian", "description": "Mushrooms, peppers, onions, olives", "price": 15.99},
  ],
  "salads": [
    {"name": "Caesar Salad", "description": "Romaine, parmesan, croutons", "price": 8.99},
    {"name": "Greek Salad", "description": "Feta, olives, cucumber, tomato", "price": 9.99},
    {"name": "Garden Salad", "description": "Mixed greens, vegetables", "price": 7.99},
  ],
  "sides": [
    {"name": "French Fries", "description": "Crispy golden fries", "price": 4.99},
    {"name": "Onion Rings", "description": "Beer-battered rings", "price": 5.99},
    {"name": "Coleslaw", "description": "Fresh cabbage slaw", "price": 3.99},
  ],
}

PIZZA_SIZES = ["small", "medium", "large"]

def menu_items_flat():
  items = []
  for category in MENU.values():
    for item in category:
      items.append(item)
  return items

def find_menu_item_by_name(text: str):
  t = text.lower()
  for item in menu_items_flat():
    if item["name"].lower() in t:
      return item
  return None

def vegetarian_options():
  opts = []
  for item in MENU["pizzas"]:
    if item["name"].lower() in {"vegetarian", "margherita"}:
      opts.append(item)
  for item in MENU["salads"]:
    opts.append(item)
  for item in MENU["burgers"]:
    if item["name"].lower() == "veggie burger":
      opts.append(item)
  return opts








