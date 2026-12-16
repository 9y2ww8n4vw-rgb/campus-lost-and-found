"""Predefined containers. Seeded once, with no users or reports."""

from models import Category, ItemType, db

CATEGORIES = [
    {
        "slug": "electronics",
        "name": "Electronics",
        "icon": "laptop",
        "description": "Laptops, phones, chargers and the accessories that keep campus running.",
        "types": [
            "Laptops", "Mobile phones", "Tablets", "Chargers", "Power banks",
            "Earphones and headphones", "Smartwatches", "USB flash drives",
            "Calculators", "Computer accessories",
        ],
    },
    {
        "slug": "identification",
        "name": "Student ID & Academic Documents",
        "icon": "id-card",
        "description": "Student cards, transcripts and academic papers. Personal details stay private.",
        "types": [
            "Student ID cards", "Admission letters", "Examination cards",
            "Academic transcripts", "Library cards", "Student registration documents",
            "Certificates", "Lecture notes", "Notebooks", "Assignment documents",
        ],
    },
    {
        "slug": "health",
        "name": "Health & Insurance",
        "icon": "heart",
        "description": "NHIS cards, insurance cards and medical documents. Medical details are never public.",
        "sensitive": True,
        "types": [
            "NHIS cards", "Private health insurance cards", "Medical appointment cards",
            "Hospital documents", "Prescriptions", "Medical reports",
        ],
    },
    {
        "slug": "bags",
        "name": "Bags & Personal Belongings",
        "icon": "bag",
        "description": "Backpacks, handbags, wallets, bottles and everyday carry items.",
        "types": [
            "Backpacks", "School bags", "Handbags", "Wallets", "Purses", "Suitcases",
            "Lunch boxes", "Water bottles", "Umbrellas",
        ],
    },
    {
        "slug": "clothing",
        "name": "Clothing & Accessories",
        "icon": "shirt",
        "description": "Clothes, shoes, glasses, jewellery and other wearable items.",
        "types": [
            "Shirts", "Trousers", "Dresses", "Shoes", "Slippers", "Jackets", "Caps",
            "Watches", "Glasses", "Jewellery",
        ],
    },
    {
        "slug": "keys",
        "name": "Keys & Access Items",
        "icon": "key",
        "description": "Hostel keys, padlocks and room access cards.",
        "types": [
            "House keys", "Hostel keys", "Padlocks", "Room access cards",
            "Vehicle keys", "Bicycle keys",
        ],
    },
    {
        "slug": "finance",
        "name": "Financial & Payment Items",
        "icon": "wallet",
        "description": "Bank cards, payment receipts and wallets. Card numbers are always hidden.",
        "sensitive": True,
        "types": [
            "Bank cards", "ATM cards", "Mobile money cards", "Student payment receipts",
            "Wallets containing money",
        ],
    },
    {
        "slug": "sports",
        "name": "Sports & Recreation",
        "icon": "trophy",
        "description": "Sportswear, gym bags, balls and training equipment.",
        "types": [
            "Footballs", "Sportswear", "Gym bags", "Sports shoes",
            "Sporting equipment", "Water bottles",
        ],
    },
    {
        "slug": "other",
        "name": "Other Items",
        "icon": "box",
        "description": "Anything that does not fit the other containers. Describe it clearly.",
        "types": ["Other belongings"],
    },
]

# Item types that must never show details to other students.
SENSITIVE_TYPES = {"Student ID cards", "Academic transcripts"}


def seed_categories():
    """Idempotent: add missing categories and types without touching reports or users."""
    changed = False
    for order, data in enumerate(CATEGORIES):
        category = Category.query.filter_by(slug=data["slug"]).first()
        if category is None:
            category = Category(slug=data["slug"])
            db.session.add(category)
            changed = True
        category.name = data["name"]
        category.icon = data["icon"]
        category.description = data["description"]
        category.is_sensitive = bool(data.get("sensitive", False))
        category.is_active = True
        category.sort_order = order
        db.session.flush()

        existing = {t.slug for t in category.item_types}
        for type_name in data["types"]:
            slug = type_name.lower().replace("&", "and").replace("/", " ").replace(" ", "-")
            if slug in existing:
                continue
            db.session.add(
                ItemType(
                    category_id=category.id,
                    name=type_name,
                    slug=slug,
                    is_sensitive=type_name in SENSITIVE_TYPES,
                )
            )
            changed = True
    if changed:
        db.session.commit()
