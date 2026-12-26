"""What the one-time prices mean in THIS app (Lifetime.py is the same in every app; this file is the app's own).

    PRICE      the fighter's extras, once, in US dollars (checked in Training.extras)
    GYM_PRICE  one gym, once (checked in Gyms.paid)
    FREE/PAID  the two lists on the offer
Nothing sold here changes a score, a rating, a rank, points or who meets whom.
"""
APP_NAME = "Subsudo"
FREE = [
    "Every bout, the ref, ratings, belts and boards",
    "All four levels of called rounds",
    "The six-week beginner ladder, warm-ups, left-handed mode",
    "One note after every round, your first and latest round compared",
    "Every combination a coach sends you, and two of your own",
    "Bag work, friend invites, posters",
]
PAID = [
    "Your own called workouts: your combinations, up to 12 rounds",
    "20 combinations of your own instead of two",
    "Compare any two of your rounds, not only the first and the latest",
    "Four more leathers for your bag in the gym",
]
PRICE = 9
GYM_PRICE = 149
GYM_FREE_MEMBERS, GYM_MAX_MEMBERS = 8, 300
CAPS = {}
FREE_CAPS = {}
