"""Demo mode: sample marketplace/community data + one-click sandbox accounts.

Everything here is clearly sample data. Seed accounts have no password (they
can't be logged into); visitors get their own fresh demo account per click so
nobody overwrites anyone else's profile, chats or listings.
"""
from __future__ import annotations

import datetime as dt
import json
import secrets

from sqlalchemy.orm import Session

from app.models import (
    ROLE_BUYER,
    ROLE_FARMER,
    Comment,
    Diagnosis,
    Listing,
    Post,
    User,
    normalize_role,
)

DEMO_EMAIL_PREFIX = "demo-"
DEMO_EMAIL_DOMAIN = "@example.com"
_SEED_MARKER = "amina.bello@example.com"


def is_demo_email(email: str | None) -> bool:
    e = (email or "").lower()
    return e.startswith(DEMO_EMAIL_PREFIX) and e.endswith(DEMO_EMAIL_DOMAIN)


def _ago(hours: float) -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)


_SEED_USERS = [
    # email, name, role, location
    ("amina.bello@example.com", "Amina Bello", ROLE_FARMER, "Zaria, Kaduna"),
    ("musa.garba@example.com", "Musa Garba", ROLE_FARMER, "Dawanau, Kano"),
    ("funke.adeyemi@example.com", "Funke Adeyemi", ROLE_FARMER, "Saki, Oyo"),
    ("emeka.nwosu@example.com", "Emeka Nwosu", ROLE_FARMER, "Nsukka, Enugu"),
    ("chidi.okafor@example.com", "Chidi Okafor", ROLE_BUYER, "Mile 12, Lagos"),
    ("halima.yusuf@example.com", "Halima Yusuf", ROLE_BUYER, "Wuse, Abuja"),
    ("tunde.bakare@example.com", "Tunde Bakare", ROLE_BUYER, "Ibadan, Oyo"),
]

# seller email, title, description, category, price (NGN), unit, qty, hours ago
_SEED_LISTINGS = [
    ("amina.bello@example.com", "Fresh Roma tomatoes", "Firm, red, harvested this week. Can load from the farm gate in Zaria.", "produce", 38000, "basket", 50, 5),
    ("musa.garba@example.com", "Dried yellow maize", "Well-dried (13% moisture), cleaned and bagged. Ready for pickup.", "produce", 62000, "100kg bag", 120, 20),
    ("funke.adeyemi@example.com", "Cassava tubers", "Fresh TME 419 cassava, 12 months old. Good for garri and fufu processing.", "produce", 180000, "tonne", 15, 30),
    ("emeka.nwosu@example.com", "Broiler chickens (6 weeks)", "Vaccinated, healthy birds averaging 2.2kg live weight.", "livestock", 9500, "bird", 300, 8),
    ("funke.adeyemi@example.com", "Improved cassava stems (TME 419)", "Disease-free stems from a certified multiplication plot.", "seeds", 2500, "bundle", 400, 50),
    ("musa.garba@example.com", "16L knapsack sprayer", "Lightly used, new nozzle and straps. Works perfectly.", "tools", 28000, "unit", 3, 70),
    ("amina.bello@example.com", "Poultry manure", "Dry, composted poultry manure. Great for vegetables.", "fertilizers", 4000, "50kg bag", 80, 90),
]

# buyer email, title, description, category, price (NGN), unit, qty, hours ago
_SEED_WANTED = [
    ("chidi.okafor@example.com", "Tomatoes, 200 baskets weekly", "Mile 12 trader looking for a steady weekly supply. Can arrange the truck.", "produce", 40000, "basket", 200, 3),
    ("halima.yusuf@example.com", "Fresh red pepper (tatashe)", "Restaurant group in Abuja. Need consistent quality every week.", "produce", 30000, "bag", 40, 12),
    ("tunde.bakare@example.com", "Yellow maize, 30 tonnes", "Feed mill buying for the next production cycle. Moisture below 14%.", "produce", 600000, "tonne", 30, 26),
    ("halima.yusuf@example.com", "Live goats", "Buying healthy goats ahead of the festive season.", "livestock", 85000, "goat", 25, 40),
]

# author email, topic, title, body, hours ago, [(commenter email, body)]
_SEED_POSTS = [
    ("amina.bello@example.com", "pests", "Tiny holes in my tomato fruits: is this Tuta absoluta?",
     "Leaves have pale, papery patches and some fruits have small holes. Started last week after the rains. What's worked for you?",
     6, [("musa.garba@example.com", "Sounds like Tuta. Pheromone traps helped me a lot, and remove the affected fruits early."),
         ("emeka.nwosu@example.com", "Rotate your sprays too, they build resistance fast.")]),
    ("musa.garba@example.com", "crops", "Fall armyworm in young maize",
     "Seeing ragged leaves and sawdust-like frass in the whorls on my 3-week maize. How early do you start scouting?",
     28, [("funke.adeyemi@example.com", "I check the whorls twice a week from emergence. Early action is everything.")]),
    ("emeka.nwosu@example.com", "livestock", "Newcastle vaccination schedule for broilers",
     "What schedule are you all using for Newcastle disease in broilers? Want to compare notes before my next batch.",
     50, [("amina.bello@example.com", "Ask your local vet for the schedule that fits your area, and keep the vaccine cold all the way to the farm.")]),
    ("chidi.okafor@example.com", "market", "Buying tomatoes directly from farmers",
     "I'm a trader at Mile 12. I want to buy directly from farms in the north instead of through three middlemen. Who is harvesting in the next month?",
     10, [("amina.bello@example.com", "I'll have about 50 baskets ready next week in Zaria. Check my listing.")]),
    ("funke.adeyemi@example.com", "finance", "Has anyone used a cooperative loan for inputs?",
     "Thinking of joining a cooperative to access input loans for next season. Any experiences, good or bad?",
     75, []),
]


def seed(db: Session) -> bool:
    """Create the sample sellers, buyers, listings and posts once. Idempotent."""
    if db.query(User).filter(User.email == _SEED_MARKER).first():
        return False

    users: dict[str, User] = {}
    for email, name, role, location in _SEED_USERS:
        u = User(email=email, full_name=name, hashed_password="", role=role,
                 location=location, country="Nigeria", created_at=_ago(24 * 30))
        db.add(u)
        users[email] = u
    db.flush()

    for rows, ltype in ((_SEED_LISTINGS, "sell"), (_SEED_WANTED, "buy")):
        for email, title, desc, cat, price, unit, qty, hrs in rows:
            seller = users[email]
            db.add(Listing(seller_id=seller.id, title=title, description=desc, category=cat,
                           listing_type=ltype, price=price, currency="NGN", unit=unit,
                           quantity=qty, location=seller.location, created_at=_ago(hrs)))

    for email, topic, title, body, hrs, comments in _SEED_POSTS:
        author = users[email]
        post = Post(author_id=author.id, author_name=author.full_name, author_role=author.role,
                    title=title, body=body, topic=topic, likes=len(comments) + 2,
                    created_at=_ago(hrs))
        db.add(post)
        db.flush()
        for i, (c_email, c_body) in enumerate(comments):
            c = users[c_email]
            db.add(Comment(post_id=post.id, author_id=c.id, author_name=c.full_name,
                           author_role=c.role, body=c_body, created_at=_ago(hrs - 1 - i)))

    db.commit()
    return True


_PROFILES = {
    ROLE_FARMER: dict(
        full_name="Demo Farmer", location="Zaria, Kaduna", country="Nigeria",
        farm_size_hectares=4.0, primary_crops="Tomato, Maize, Pepper",
        livestock="Poultry, Goats", farming_experience_years=6, soil_type="Sandy loam",
        irrigation="Rain-fed with a small pump",
        goals="Cut tomato losses to disease and sell directly to buyers in Lagos and Abuja",
    ),
    ROLE_BUYER: dict(
        full_name="Demo Buyer", location="Mile 12, Lagos", country="Nigeria",
        goals="Source tomatoes, pepper and maize directly from farmers at fair prices",
    ),
}


def create_demo_user(db: Session, role: str) -> User:
    """A fresh sandbox account with a filled-in profile and a little history."""
    role = normalize_role(role)
    seed(db)
    user = User(
        email=f"{DEMO_EMAIL_PREFIX}{role}-{secrets.token_hex(4)}{DEMO_EMAIL_DOMAIN}",
        hashed_password="",
        role=role,
        **_PROFILES[role],
    )
    db.add(user)
    db.flush()

    if role == ROLE_FARMER:
        db.add(Diagnosis(
            user_id=user.id, media_type="image", subject="plant", crop_hint="Tomato",
            disease_name="Tomato Early Blight", confidence=0.87,
            cause="Fungus Alternaria solani, spread by rain splash and favoured by warm, humid weather. "
                  "It starts on older, lower leaves.",
            immediate_solution="Remove and destroy the affected lower leaves, avoid wetting the foliage, "
                               "and apply a protective fungicide such as mancozeb or a copper-based product "
                               "as the label directs.",
            prevention_strategies=json.dumps([
                "Rotate tomatoes with non-solanaceous crops for 2-3 seasons",
                "Stake and prune plants to improve airflow",
                "Mulch to stop soil splashing onto leaves",
                "Use certified, disease-free seedlings",
            ]),
            raw={"sample": True}, created_at=_ago(48),
        ))
        db.add(Listing(seller_id=user.id, title="Fresh tomatoes, 20 baskets",
                       description="Sample listing from your demo farm.", category="produce",
                       listing_type="sell", price=38000, currency="NGN", unit="basket",
                       quantity=20, location=user.location, created_at=_ago(2)))
    else:
        db.add(Listing(seller_id=user.id, title="Yellow maize, 10 tonnes",
                       description="Sample request from your demo account.", category="produce",
                       listing_type="buy", price=600000, currency="NGN", unit="tonne",
                       quantity=10, location=user.location, created_at=_ago(2)))

    db.commit()
    db.refresh(user)
    return user
