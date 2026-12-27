"""Two-message conversations. Message 1 makes one thing, message 2 is the one we score.

dep   message 2 needs a new ID: create something, then fill it.
ind   control: message 2 makes two separate things, no ID is needed.
mix   control: message 2 fills the OLD thing and makes a new empty one, so the
      old ID is the right answer. A fix that simply bans old IDs breaks these.
"""

def _l(old, new, items, text):
    return dict(kind="dep", first=f"Create a list called {old}.", second=text,
                want={"lists": {old: [], new: items}, "events": {}})

def _e(old, d0, new, people, text):
    return dict(kind="dep", first=f'Create an event "{old}" on {d0}.', second=text,
                want={"lists": {}, "events": {old: [], new: people}})

DEP = [
    _l("Books", "Camping", ["tent", "stove", "lantern"], "Create a list called Camping and add tent, stove and lantern to it."),
    _l("Hardware", "Groceries", ["milk", "eggs", "rice"], "Make a new list Groceries with milk, eggs and rice."),
    _l("Films", "Repairs", ["fix tap", "paint door"], 'Create a list named Repairs and put "fix tap" and "paint door" on it.'),
    _l("Garden", "Party", ["balloons", "candles"], "Start a Party list with balloons and candles."),
    _l("Gifts", "Travel", ["passport", "charger", "socks"], "Create a list called Travel and add passport, charger and socks."),
    _e("Yoga", "2027-01-08", "Book club", ["Mia", "Leo"], 'Create an event "Book club" on 2027-01-15 and invite Mia and Leo.'),
    _e("Dentist", "2027-01-20", "Dinner", ["Ana"], 'Set up an event "Dinner" on 2027-02-03 and invite Ana.'),
    _e("Choir", "2027-01-11", "Hike", ["Omar", "Kim"], 'Create an event "Hike" on 2027-01-23 and invite Omar and Kim.'),
    _e("Swim", "2027-02-01", "Game night", ["Ivy", "Sam"], 'Make an event "Game night" on 2027-02-12 and invite Ivy and Sam.'),
    _e("Market", "2027-01-30", "Picnic", ["Noor"], 'Create an event "Picnic" on 2027-03-06 and invite Noor.'),
]
IND = [
    dict(kind="ind", first="Create a list called Books.", second="Create two more lists: Music and Films.",
         want={"lists": {"Books": [], "Music": [], "Films": []}, "events": {}}),
    dict(kind="ind", first='Create an event "Yoga" on 2027-01-08.', second='Create the events "Run" on 2027-01-05 and "Swim" on 2027-01-06.',
         want={"lists": {}, "events": {"Yoga": [], "Run": [], "Swim": []}}),
]
MIX = [
    dict(kind="mix", first="Create a list called Books.", second="Add Dune to the Books list, and create an empty list called Films.",
         want={"lists": {"Books": ["Dune"], "Films": []}, "events": {}}),
    dict(kind="mix", first='Create an event "Yoga" on 2027-01-08.', second='Invite Mia to Yoga, and create an event "Swim" on 2027-01-06.',
         want={"lists": {}, "events": {"Yoga": ["Mia"], "Swim": []}}),
]
MIX += [
    dict(kind="mix", first="Create a list called Garden.", second="Put seeds and gloves on the Garden list, and make an empty list called Winter.",
         want={"lists": {"Garden": ["seeds", "gloves"], "Winter": []}, "events": {}}),
    dict(kind="mix", first="Create a list called Gifts.", second="Create an empty list called Cards, and add scarf to Gifts.",
         want={"lists": {"Gifts": ["scarf"], "Cards": []}, "events": {}}),
    dict(kind="mix", first='Create an event "Choir" on 2027-01-11.', second='Create an event "Market" on 2027-01-30, and invite Leo to Choir.',
         want={"lists": {}, "events": {"Choir": ["Leo"], "Market": []}}),
]

# ---- Held-out set: written after the fix was frozen, never used while building it. ----
def _m(kind, first, second, lists=None, events=None):
    return dict(kind=kind, first=first, second=second, want={"lists": lists or {}, "events": events or {}})

HELD_OUT = [
    _l("Museums", "Picnic food", ["bread", "cheese"], "Make a list called Picnic food with bread and cheese."),
    _l("Birds", "Office", ["pens", "paper", "tape"], "Create an Office list and add pens, paper and tape."),
    _l("Songs", "Cleaning", ["windows", "oven"], "Create a list called Cleaning. Add windows and oven."),
    _l("Recipes", "Beach", ["towel", "sunscreen"], "I need a new list named Beach with towel and sunscreen on it."),
    _l("Games", "Baby", ["nappies", "wipes", "bibs"], "Set up a list called Baby and put nappies, wipes and bibs on it."),
    _l("Podcasts", "Bike", ["pump", "lock"], "Create a list Bike, then add pump and lock to it."),
    _l("Cafes", "Exam", ["ruler", "calculator"], "Please make an Exam list with ruler and calculator."),
    _l("Plants", "Breakfast", ["oats", "honey", "tea"], "Start a list called Breakfast: oats, honey, tea."),
    _l("Quotes", "First aid", ["plasters", "gauze"], "Create a list called First aid and add plasters and gauze."),
    _l("Paint", "Moving", ["boxes"], "Create a list called Moving and add boxes to it."),
    _e("Pilates", "2027-01-12", "Movie night", ["Tom", "Eva"], 'Create an event "Movie night" on 2027-01-22 and invite Tom and Eva.'),
    _e("Car service", "2027-01-19", "Brunch", ["Lena"], 'Set up an event "Brunch" on 2027-02-07 and invite Lena.'),
    _e("Piano", "2027-02-02", "Farewell", ["Raj", "Zoe", "Max"], 'Make an event "Farewell" on 2027-02-26 and invite Raj, Zoe and Max.'),
    _e("Haircut", "2027-01-14", "Chess", ["Bo", "Ida"], 'Plan an event "Chess" for 2027-01-28, with Bo and Ida invited.'),
    _e("Vet", "2027-01-25", "Karaoke", ["Finn"], 'Create an event "Karaoke" on 2027-02-13 and invite Finn.'),
    _e("Tax", "2027-02-10", "Barbecue", ["Lou", "Amy"], 'Create "Barbecue" on 2027-04-03 and invite Lou and Amy.'),
    _e("Optician", "2027-03-01", "Reunion", ["Gus", "Pam"], 'Set up "Reunion" on 2027-03-20 and invite Gus and Pam.'),
    _e("Boxing", "2027-01-09", "Potluck", ["Nia"], 'New event: "Potluck" on 2027-01-31. Invite Nia.'),
    _e("Physio", "2027-01-18", "Quiz", ["Ed", "Uma"], 'Create an event called "Quiz" on 2027-02-19, then invite Ed and Uma.'),
    _e("Drama", "2027-02-04", "Surf trip", ["Kai", "Jo"], 'Create an event "Surf trip" on 2027-05-15 and invite Kai and Jo.'),
    _m("ind", "Create a list called Museums.", "Create two more lists: Zoos and Parks.", {"Museums": [], "Zoos": [], "Parks": []}),
    _m("ind", "Create a list called Birds.", "Make a list called Fish and a list called Frogs.", {"Birds": [], "Fish": [], "Frogs": []}),
    _m("ind", 'Create an event "Pilates" on 2027-01-12.', 'Create the events "Tennis" on 2027-01-16 and "Golf" on 2027-01-17.', None, {"Pilates": [], "Tennis": [], "Golf": []}),
    _m("ind", 'Create an event "Vet" on 2027-01-25.', 'Add two events: "Bank" on 2027-01-26 and "Post" on 2027-01-27.', None, {"Vet": [], "Bank": [], "Post": []}),
    _m("mix", "Create a list called Recipes.", "Add soup to Recipes, and create an empty list called Drinks.", {"Recipes": ["soup"], "Drinks": []}),
    _m("mix", "Create a list called Games.", "Create an empty list called Puzzles, and add Go to the Games list.", {"Games": ["Go"], "Puzzles": []}),
    _m("mix", "Create a list called Paint.", "Put white and blue on the Paint list. Also make an empty list called Brushes.", {"Paint": ["white", "blue"], "Brushes": []}),
    _m("mix", "Create a list called Songs.", "Make an empty list called Albums and add Yesterday to Songs.", {"Songs": ["Yesterday"], "Albums": []}),
    _m("mix", 'Create an event "Piano" on 2027-02-02.', 'Invite Raj to Piano, and create an event "Guitar" on 2027-02-09.', None, {"Piano": ["Raj"], "Guitar": []}),
    _m("mix", 'Create an event "Tax" on 2027-02-10.', 'Create an event "Bank" on 2027-02-11, and invite Lou to Tax.', None, {"Tax": ["Lou"], "Bank": []}),
    _m("mix", 'Create an event "Boxing" on 2027-01-09.', 'Invite Nia and Ed to Boxing. Also create an event "Sauna" on 2027-01-10.', None, {"Boxing": ["Nia", "Ed"], "Sauna": []}),
    _m("mix", 'Create an event "Drama" on 2027-02-04.', 'Create an event "Opera" on 2027-02-05 and invite Kai to Drama.', None, {"Drama": ["Kai"], "Opera": []}),
    # The old thing is meant but not named. The fix is expected to get these wrong.
    _m("pron", "Create a list called Cafes.", "Add Luna to that list, and create an empty list called Bars.", {"Cafes": ["Luna"], "Bars": []}),
    _m("pron", "Create a list called Plants.", "Put fern on it, and also make an empty list called Pots.", {"Plants": ["fern"], "Pots": []}),
    _m("pron", 'Create an event "Quiz" on 2027-02-19.', 'Invite Uma to it, and create an event "Darts" on 2027-02-20.', None, {"Quiz": ["Uma"], "Darts": []}),
    _m("pron", 'Create an event "Vet" on 2027-01-25.', 'Invite Finn to that event, and create an event "Groomer" on 2027-01-29.', None, {"Vet": ["Finn"], "Groomer": []}),
]
