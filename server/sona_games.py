"""Always Talking With Sona games: trivia, word games, name tests, simulators and more,
and games that people make themselves (trivia quizzes and "Which one are
you?" tests).

Always Talking With Sona
Copyright (C) 2026 Carol and Josh (jhdrummer3)
License: GNU Affero General Public License, version 3 (AGPL-3.0).

Every game is text and choices, run here on the server, so the web page
and the desktop app show them the same way, and they work with speech,
braille and large print alike. No game has a timer, and nothing is told
only by a sound or a colour.

A game has start(rng, name) -> state, and answer(state, value, rng),
which changes the state. view(state) says what to show: the text, the
choices, whether a typed answer is wanted, and whether it is over.
All questions, words and stories here are original to Always Talking With Sona.
"""
import random

# ---------- trivia ----------
# (question, right answer, three wrong answers)
TRIVIA = {
    "animals": ("Animal Trivia", "Twelve questions about animals.", [
        ("What is the largest animal that has ever lived?", "The blue whale",
         ["The African elephant", "The giraffe", "The great white shark"]),
        ("How many legs does a spider have?", "8", ["6", "10", "12"]),
        ("Which bird is known for copying human speech?", "The parrot",
         ["The owl", "The robin", "The penguin"]),
        ("What is a baby kangaroo called?", "A joey",
         ["A kit", "A cub", "A calf"]),
        ("Which is the fastest animal on land?", "The cheetah",
         ["The lion", "The horse", "The greyhound"]),
        ("What do honeybees make?", "Honey",
         ["Silk", "Maple syrup", "Butter"]),
        ("Which of these is a mammal that can truly fly?", "The bat",
         ["The flying squirrel", "The ostrich", "The penguin"]),
        ("How many hearts does an octopus have?", "3", ["1", "2", "4"]),
        ("What is a group of lions called?", "A pride",
         ["A pack", "A herd", "A flock"]),
        ("What do frogs start their lives as?", "Tadpoles",
         ["Caterpillars", "Chicks", "Pups"]),
        ("What color is a polar bear's skin, under its fur?", "Black",
         ["White", "Pink", "Yellow"]),
        ("Which animal carries its home on its back?", "The snail",
         ["The rabbit", "The fox", "The duck"]),
    ]),
    "science": ("Science and Nature Trivia", "Twelve questions about "
                "science, space and nature.", [
        ("Which planet is known as the Red Planet?", "Mars",
         ["Venus", "Jupiter", "Saturn"]),
        ("Which gas do plants take in from the air to make food?",
         "Carbon dioxide", ["Oxygen", "Helium", "Hydrogen"]),
        ("At how many degrees Celsius does water freeze?", "0",
         ["32", "10", "100"]),
        ("What is the closest star to Earth?", "The Sun",
         ["The North Star", "Sirius", "Alpha Centauri"]),
        ("How many planets are in our solar system?", "8",
         ["7", "9", "10"]),
        ("Which part of the body pumps blood?", "The heart",
         ["The lungs", "The liver", "The stomach"]),
        ("What do we call balls of ice that fall from storm clouds?",
         "Hail", ["Sleet", "Fog", "Dew"]),
        ("Which force keeps our feet on the ground?", "Gravity",
         ["Magnetism", "Friction", "Wind"]),
        ("What is the hardest natural material?", "Diamond",
         ["Gold", "Iron", "Granite"]),
        ("Which is the largest planet in our solar system?", "Jupiter",
         ["Saturn", "Earth", "Neptune"]),
        ("How many bones does an adult human have?", "206",
         ["186", "226", "306"]),
        ("What does a caterpillar become?", "A butterfly or a moth",
         ["A beetle", "A bee", "A dragonfly"]),
    ]),
    "geography": ("World Geography Trivia", "Twelve questions about "
                  "countries, oceans and places.", [
        ("Which is the largest ocean on Earth?", "The Pacific Ocean",
         ["The Atlantic Ocean", "The Indian Ocean", "The Arctic Ocean"]),
        ("On which continent is Egypt?", "Africa",
         ["Asia", "Europe", "South America"]),
        ("What is the capital of Canada?", "Ottawa",
         ["Toronto", "Vancouver", "Montreal"]),
        ("Which is the longest river in South America?", "The Amazon",
         ["The Nile", "The Mississippi", "The Danube"]),
        ("How many continents are there?", "7", ["5", "6", "8"]),
        ("What is the capital of Japan?", "Tokyo",
         ["Kyoto", "Osaka", "Seoul"]),
        ("Which country is often said to be shaped like a boot?", "Italy",
         ["Spain", "Greece", "Chile"]),
        ("What is the largest hot desert in the world?", "The Sahara",
         ["The Gobi", "The Mojave", "The Kalahari"]),
        ("Mount Everest is on the border of Nepal and which other country?",
         "China", ["India", "Bhutan", "Pakistan"]),
        ("Which state of the United States is made up of islands in the "
         "Pacific Ocean?", "Hawaii", ["Alaska", "Florida", "Maine"]),
        ("What is the capital of Australia?", "Canberra",
         ["Sydney", "Melbourne", "Perth"]),
        ("Which country has the most people?", "India",
         ["The United States", "Brazil", "Russia"]),
    ]),
    "music": ("Music Trivia", "Twelve questions about instruments, songs "
              "and sound.", [
        ("How many keys does a standard piano have?", "88",
         ["76", "61", "100"]),
        ("How many strings does a standard guitar have?", "6",
         ["4", "5", "8"]),
        ("To which family of instruments does the trumpet belong?",
         "Brass", ["Woodwind", "Strings", "Percussion"]),
        ("How many lines does a music staff have?", "5",
         ["4", "6", "7"]),
        ("What is a group of four musicians called?", "A quartet",
         ["A trio", "A duet", "A quintet"]),
        ("What does the word forte mean in music?", "Loud",
         ["Soft", "Fast", "Slow"]),
        ("Which famous composer kept writing music after he lost his "
         "hearing?", "Ludwig van Beethoven",
         ["Wolfgang Amadeus Mozart", "Johann Sebastian Bach",
          "Frederic Chopin"]),
        ("What is a violin played with?", "A bow",
         ["A pick", "A mallet", "A reed only"]),
        ("In four four time, how many beats does a whole note last?", "4",
         ["1", "2", "8"]),
        ("Which of these is a woodwind, even though it is made of metal?",
         "The saxophone", ["The trumpet", "The tuba", "The trombone"]),
        ("What is the highest singing voice in a choir?", "Soprano",
         ["Alto", "Tenor", "Bass"]),
        ("Which instrument has black and white keys and also pipes, and is "
         "often found in churches?", "The pipe organ",
         ["The harp", "The accordion", "The xylophone"]),
    ]),
}

SCRAMBLE_WORDS = [
    ("apple", "a fruit"), ("garden", "where flowers grow"),
    ("kitten", "a young cat"), ("rainbow", "colors in the sky after rain"),
    ("guitar", "an instrument with strings"), ("pencil", "you write with it"),
    ("blanket", "it keeps you warm in bed"), ("cookie", "a sweet baked treat"),
    ("window", "you look through it"), ("rocket", "it flies into space"),
    ("castle", "a king lives there"), ("planet", "Earth is one"),
    ("banana", "a long yellow fruit"), ("dragon", "a creature in stories"),
    ("friend", "someone you like to spend time with"),
    ("summer", "the warmest season"), ("bubble", "it floats and pops"),
    ("candle", "it has a small flame"), ("pirate", "a sailor who hunts "
                                         "treasure"),
    ("flower", "it blooms in spring"), ("orange", "a fruit and a color"),
    ("puzzle", "you put the pieces together"), ("turtle", "a slow animal "
                                                "with a shell"),
    ("singer", "someone who sings"),
]

GUESS_WORDS = [
    ("elephant", "an animal"), ("umbrella", "it keeps you dry"),
    ("sunshine", "the weather"), ("keyboard", "you type on it"),
    ("pancake", "a breakfast food"), ("library", "a place with books"),
    ("volcano", "a mountain"), ("penguin", "a bird"),
    ("chocolate", "a sweet"), ("birthday", "a special day"),
    ("treasure", "pirates look for it"), ("lantern", "it gives light"),
    ("snowman", "made in winter"), ("butterfly", "an insect"),
    ("trumpet", "an instrument"), ("sandwich", "a lunch food"),
]

LETTERS = "abcdefghijklmnopqrstuvwxyz"
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
HERO_FIRST = dict(zip(LETTERS, [
    "Amazing", "Brave", "Cosmic", "Daring", "Electric", "Fearless",
    "Golden", "Heroic", "Invisible", "Jolly", "Kind", "Lightning", "Mighty",
    "Noble", "Outstanding", "Powerful", "Quick", "Radiant", "Super",
    "Thundering", "Unstoppable", "Valiant", "Wonder", "Xtra", "Young",
    "Zooming"]))
HERO_SECOND = ["Comet", "Thunder", "Spark", "Falcon", "Shadow", "Phoenix",
               "Blaze", "Tide", "Star", "Storm", "Frost", "Wolf"]
CAFE_FIRST = dict(zip(LETTERS, [
    "Apple", "Butter", "Cinnamon", "Daisy", "Espresso", "Fig", "Ginger",
    "Honey", "Iced", "Jam", "Kettle", "Lemon", "Maple", "Nutmeg", "Oatmeal",
    "Peach", "Quince", "Raspberry", "Sugar", "Toffee", "Upside", "Vanilla",
    "Waffle", "Xmas", "Yellow", "Zesty"]))
CAFE_SECOND = ["Mug", "Corner", "Nook", "Teapot", "Bakery", "Bean",
               "Muffin", "Cottage", "Porch", "Window", "Hearth", "Biscuit"]

SEASON_TEST = {
    "title": "Which Season Are You?",
    "about": "Six easy questions. Find out which season matches you.",
    "results": [
        ("Spring", "You love new starts, fresh ideas and helping things "
                   "grow. People feel hopeful around you."),
        ("Summer", "You are bright, fun and full of energy. You make every "
                   "day feel like a holiday."),
        ("Autumn", "You are cozy, thoughtful and kind. You notice the "
                   "little things that make life warm."),
        ("Winter", "You are calm, wise and loyal. You make quiet moments "
                   "feel special."),
    ],
    "questions": [
        ("Pick a drink.", ["Fresh lemonade with mint", "An ice cold fruit "
                           "smoothie", "Warm apple cider",
                           "Hot cocoa with marshmallows"]),
        ("Pick a sound.", ["Birds singing in the morning", "Waves at the "
                           "beach", "Leaves crunching under your feet",
                           "A crackling fireplace"]),
        ("Pick a weekend plan.", ["Planting a garden", "A picnic and a swim",
                                  "Baking a pie with friends",
                                  "A good book and a blanket"]),
        ("Pick a word.", ["New", "Bright", "Cozy", "Peaceful"]),
        ("Pick a pet.", ["A baby bunny", "A playful puppy", "A sleepy cat",
                         "A wise old owl"]),
        ("Pick a feeling.", ["Hopeful", "Excited", "Grateful", "Calm"]),
    ],
}


class Game:
    key = ""
    title = ""
    category = ""
    about = ""

    def start(self, rng, name):
        raise NotImplementedError

    def view(self, state):
        raise NotImplementedError

    def answer(self, state, value, rng):
        raise NotImplementedError


def choices(*labels):
    return [{"value": str(i), "label": label} for i, label in enumerate(labels)]


def over(text, score=None, total=None, share=""):
    return {"text": text, "choices": [], "input": None, "done": True,
            "score": score, "total": total, "share": share}


def asking(text, options=None, typed=None, progress="", score=None,
           total=None):
    return {"text": text, "choices": options or [], "input":
            {"label": typed} if typed else None, "done": False,
            "progress": progress, "score": score, "total": total}


# ---------- quizzes: built-in trivia and people's own ----------
class Quiz(Game):
    category = "Trivia"

    def __init__(self, key, title, about, questions, rounds=10,
                 shuffle_questions=True):
        self.key, self.title, self.about = key, title, about
        self.questions = questions      # (question, right, [wrong...])
        self.rounds = min(rounds, len(questions))
        self.shuffle = shuffle_questions

    def start(self, rng, name):
        order = list(range(len(self.questions)))
        if self.shuffle:
            rng.shuffle(order)
        qs = []
        for i in order[:self.rounds]:
            q, right, wrong = self.questions[i]
            opts = [right] + list(wrong)
            rng.shuffle(opts)
            qs.append({"q": q, "opts": opts, "right": opts.index(right)})
        return {"qs": qs, "at": 0, "score": 0, "said": ""}

    def view(self, s):
        n = len(s["qs"])
        if s["at"] >= n:
            pct = s["score"] * 100 // n if n else 0
            words = ("Perfect!" if pct == 100 else "Great job!" if pct >= 70
                     else "Good try!" if pct >= 40 else "Keep practicing!")
            return over(f"{s['said']} You got {s['score']} of {n} right. "
                        f"{words}".strip(), s["score"], n,
                        f"I got {s['score']} of {n} in {self.title}.")
        q = s["qs"][s["at"]]
        return asking(f"{s['said']} Question {s['at'] + 1} of {n}: "
                      f"{q['q']}".strip(), choices(*q["opts"]),
                      progress=f"Question {s['at'] + 1} of {n}",
                      score=s["score"], total=n)

    def answer(self, s, value, rng):
        q = s["qs"][s["at"]]
        try:
            pick = int(value)
        except (TypeError, ValueError):
            return
        if not 0 <= pick < len(q["opts"]):
            return
        if pick == q["right"]:
            s["score"] += 1
            s["said"] = "Right!"
        else:
            s["said"] = f"Not quite. The answer is {q['opts'][q['right']]}."
        s["at"] += 1


# ---------- "Which one are you?" tests ----------
class PersonalityTest(Game):
    category = "Name tests and personality"

    def __init__(self, key, title, about, results, questions):
        """results: [(name, about)]; questions: [(question, [(choice,
        result index)])]."""
        self.key, self.title, self.about = key, title, about
        self.results = results
        self.questions = questions

    def start(self, rng, name):
        return {"at": 0, "points": [0] * len(self.results)}

    def view(self, s):
        if s["at"] >= len(self.questions):
            best = max(range(len(self.results)), key=lambda i: s["points"][i])
            name, about = self.results[best]
            return over(f"You are {name}! {about}", share=f"I took "
                        f"{self.title} and got {name}!")
        q, opts = self.questions[s["at"]]
        return asking(f"Question {s['at'] + 1} of {len(self.questions)}: {q}",
                      choices(*[c for c, _r in opts]),
                      progress=f"Question {s['at'] + 1} of "
                               f"{len(self.questions)}")

    def answer(self, s, value, rng):
        opts = self.questions[s["at"]][1]
        try:
            pick = int(value)
        except (TypeError, ValueError):
            return
        if 0 <= pick < len(opts):
            s["points"][opts[pick][1]] += 1
            s["at"] += 1


def season_test():
    t = SEASON_TEST
    qs = [(q, [(c, i) for i, c in enumerate(cs)]) for q, cs in t["questions"]]
    return PersonalityTest("season", t["title"], t["about"], t["results"], qs)


# ---------- name tests ----------
class NameMaker(Game):
    category = "Name tests and personality"

    def __init__(self, key, title, about, first, second, pattern):
        self.key, self.title, self.about = key, title, about
        self.first, self.second, self.pattern = first, second, pattern

    def start(self, rng, name):
        return {"name": "", "step": 0}

    def view(self, s):
        if s["step"] == 0:
            return asking("Type your first name, then press Enter.",
                          typed="Your first name")
        if s["step"] == 1:
            return asking(f"Thank you, {s['name']}. In which month is your "
                          "birthday?", choices(*MONTHS))
        return over(s["result"], share=s["share"])

    def answer(self, s, value, rng):
        value = (value or "").strip()
        if s["step"] == 0:
            letters = [c for c in value.lower() if c in LETTERS]
            if not letters:
                return
            s["name"] = value[:40]
            s["letter"] = letters[0]
            s["step"] = 1
        elif s["step"] == 1:
            try:
                month = int(value)
            except ValueError:
                return
            if not 0 <= month < 12:
                return
            made = self.pattern.format(self.first[s["letter"]],
                                       self.second[month])
            s["result"] = f"{s['name']}, your {self.title[5:].lower()} is: " \
                          f"{made}!"
            s["share"] = f"My {self.title[5:].lower()} is {made}! What is " \
                         "yours?"
            s["step"] = 2


# ---------- word games ----------
class WordScramble(Game):
    key, title, category = "scramble", "Word Scramble", "Word games"
    about = "Eight scrambled words. Type the word, or ask for the letters " \
            "one by one."
    ROUNDS = 8

    def start(self, rng, name):
        words = rng.sample(SCRAMBLE_WORDS, self.ROUNDS)
        rounds = []
        for w, hint in words:
            letters = list(w)
            while "".join(letters) == w:
                rng.shuffle(letters)
            rounds.append({"word": w, "hint": hint, "mixed": "".join(letters)})
        return {"rounds": rounds, "at": 0, "score": 0, "said": ""}

    def view(self, s):
        n = len(s["rounds"])
        if s["at"] >= n:
            return over(f"{s['said']} You solved {s['score']} of {n} words."
                        .strip(), s["score"], n,
                        f"I solved {s['score']} of {n} in Word Scramble.")
        r = s["rounds"][s["at"]]
        return asking(f"{s['said']} Word {s['at'] + 1} of {n}. The letters "
                      f"are: {r['mixed'].upper()}. Hint: {r['hint']}. "
                      f"It has {len(r['word'])} letters.".strip(),
                      [{"value": "!spell", "label": "Spell the letters "
                        "one by one"}, {"value": "!skip", "label": "Skip "
                                                                    "this word"}],
                      typed="Your answer", progress=f"Word {s['at'] + 1} of "
                      f"{n}", score=s["score"], total=n)

    def answer(self, s, value, rng):
        r = s["rounds"][s["at"]]
        value = (value or "").strip().lower()
        if value == "!spell":
            s["said"] = "The letters are " + ", ".join(r["mixed"].upper()) \
                + "."
            return
        if value == "!skip":
            s["said"] = f"Skipped. The word was {r['word']}."
            s["at"] += 1
            return
        if not value:
            return
        if value == r["word"]:
            s["score"] += 1
            s["said"] = f"Right! The word is {r['word']}."
            s["at"] += 1
        else:
            s["said"] = f"{value} is not it. Try again, or skip."


class LetterGuess(Game):
    key, title, category = "letters", "Letter Guess", "Word games"
    about = "Guess the hidden word one letter at a time. You may miss " \
            "seven times."
    MISSES = 7

    def start(self, rng, name):
        word, hint = rng.choice(GUESS_WORDS)
        return {"word": word, "hint": hint, "tried": [], "said": ""}

    def pattern(self, s):
        return ", ".join(c.upper() if c in s["tried"] else "blank"
                         for c in s["word"])

    def misses(self, s):
        return [c for c in s["tried"] if c not in s["word"]]

    def view(self, s):
        left = self.MISSES - len(self.misses(s))
        if all(c in s["tried"] for c in s["word"]):
            return over(f"{s['said']} You found it: {s['word']}!".strip(),
                        left, self.MISSES, f"I found the word {s['word']} "
                        f"in Letter Guess with {left} misses to spare.")
        if left <= 0:
            return over(f"{s['said']} No misses left. The word was "
                        f"{s['word']}.".strip(), 0, self.MISSES)
        tried = ", ".join(c.upper() for c in s["tried"] if len(c) == 1) \
            or "none yet"
        return asking(f"{s['said']} The word is {len(s['word'])} letters, "
                      f"{s['hint']}: {self.pattern(s)}. Letters tried: "
                      f"{tried}. Misses left: {left}.".strip(),
                      typed="One letter, or the whole word",
                      progress=f"Misses left: {left}")

    def answer(self, s, value, rng):
        value = "".join(c for c in (value or "").lower() if c in LETTERS)
        if not value:
            s["said"] = "Type a letter from A to Z."
            return
        if len(value) > 1:
            if value == s["word"]:
                s["tried"] = sorted(set(s["tried"]) | set(value))
                s["said"] = "Yes!"
            else:
                s["tried"].append("#" + value)     # counts as one miss
                s["said"] = f"{value} is not the word."
            return
        if value in s["tried"]:
            s["said"] = f"You already tried {value.upper()}."
            return
        s["tried"].append(value)
        n = s["word"].count(value)
        s["said"] = (f"Yes, {value.upper()} is in the word "
                     f"{'once' if n == 1 else f'{n} times'}." if n else
                     f"No {value.upper()}.")


class NumberGuess(Game):
    key, title, category = "number", "Number Guess", "Other fun games"
    about = "I am thinking of a number from 1 to 100. Higher or lower?"

    def start(self, rng, name):
        return {"n": rng.randint(1, 100), "tries": 0, "said": "", "won": False}

    def view(self, s):
        if s["won"]:
            return over(f"Yes! It was {s['n']}. You found it in {s['tries']} "
                        f"tries.", s["tries"], None, f"I found the number in "
                        f"{s['tries']} tries in Number Guess.")
        return asking(f"{s['said']} Guess a number from 1 to 100.".strip(),
                      typed="Your guess", progress=f"Tries: {s['tries']}")

    def answer(self, s, value, rng):
        try:
            g = int(str(value).strip())
        except ValueError:
            s["said"] = "Type a number."
            return
        if not 1 <= g <= 100:
            s["said"] = "From 1 to 100, please."
            return
        s["tries"] += 1
        if g == s["n"]:
            s["won"] = True
        else:
            s["said"] = f"{g}? It is {'higher' if s['n'] > g else 'lower'}."


# ---------- simulators ----------
class Lemonade(Game):
    key, title, category = "lemonade", "Lemonade Stand", "Simulators"
    about = "Run a lemonade stand for seven days. Check the weather, make " \
            "cups and choose a price. Start with 5 dollars."
    DAYS = 7
    WEATHER = [("hot and sunny", 1.6), ("sunny", 1.2), ("cloudy", 0.8),
               ("rainy", 0.4)]
    COST = 10           # cents for each cup made

    def start(self, rng, name):
        return {"day": 1, "money": 500, "step": "cups", "cups": 0,
                "weather": rng.randrange(4), "said": "", "sold_total": 0}

    def dollars(self, cents):
        return f"{cents // 100} dollars and {cents % 100:02d} cents"

    def view(self, s):
        if s["day"] > self.DAYS:
            profit = s["money"] - 500
            how = ("You made a profit of " + self.dollars(profit) if profit > 0
                   else "You lost " + self.dollars(-profit) if profit < 0
                   else "You broke even")
            return over(f"{s['said']} The week is over. You sold "
                        f"{s['sold_total']} cups and have "
                        f"{self.dollars(s['money'])}. {how}.".strip(),
                        s["money"], None, f"My lemonade stand ended the week "
                        f"with {self.dollars(s['money'])}!")
        weather = self.WEATHER[s["weather"]][0]
        if s["step"] == "cups":
            can = s["money"] // self.COST
            opts = [n for n in (10, 20, 30, 40, 60) if n <= can]
            if not opts:
                s["day"] = self.DAYS + 1
                return self.view(s)
            return asking(f"{s['said']} Day {s['day']} of {self.DAYS}. The "
                          f"weather today is {weather}. You have "
                          f"{self.dollars(s['money'])}. Each cup costs 10 "
                          "cents to make. How many cups will you make?"
                          .strip(), [{"value": str(n), "label":
                                      f"{n} cups"} for n in opts],
                          progress=f"Day {s['day']} of {self.DAYS}")
        return asking(f"You made {s['cups']} cups. What price will you ask "
                      "for each cup?", [{"value": str(p), "label": f"{p} cents"
                                         if p < 100 else "1 dollar"}
                                        for p in (25, 50, 75, 100)],
                      progress=f"Day {s['day']} of {self.DAYS}")

    def answer(self, s, value, rng):
        try:
            n = int(value)
        except (TypeError, ValueError):
            return
        if s["step"] == "cups":
            if n not in (10, 20, 30, 40, 60) or n * self.COST > s["money"]:
                return
            s["cups"] = n
            s["money"] -= n * self.COST
            s["step"] = "price"
            s["said"] = ""
            return
        if n not in (25, 50, 75, 100):
            return
        mood = self.WEATHER[s["weather"]][1]
        want = int((60 - n * 0.45) * mood * rng.uniform(0.8, 1.2))
        sold = max(0, min(s["cups"], want))
        s["money"] += sold * n
        s["sold_total"] += sold
        left = s["cups"] - sold
        s["said"] = (f"Day {s['day']}: you sold {sold} of {s['cups']} cups "
                     f"and earned {self.dollars(sold * n)}." +
                     (f" {left} cups were left over." if left else
                      " You sold out! Maybe make more tomorrow."))
        s["day"] += 1
        s["step"] = "cups"
        s["weather"] = rng.randrange(4)


class Farm(Game):
    key, title, category = "farm", "Little Farm", "Simulators"
    about = "Grow a little farm for twelve weeks. Plant, wait, harvest " \
            "and sell. Start with 10 dollars and three empty fields."
    WEEKS = 12
    CROPS = {"carrots": (2, 2, 6), "corn": (3, 3, 10), "pumpkins": (5, 4, 20)}

    def start(self, rng, name):
        return {"week": 1, "money": 10, "fields": [None, None, None],
                "said": ""}

    def field_words(self, s):
        out = []
        for i, f in enumerate(s["fields"]):
            if f is None:
                out.append(f"field {i + 1} is empty")
            elif f["left"] <= 0:
                out.append(f"field {i + 1} has {f['crop']} ready to "
                           "harvest")
            else:
                w = f["left"]
                out.append(f"field {i + 1} has {f['crop']}, ready in {w} "
                           f"week{'s' if w > 1 else ''}")
        return "; ".join(out)

    def view(self, s):
        if s["week"] > self.WEEKS:
            return over(f"{s['said']} The season is over. Your farm earned "
                        f"you {s['money']} dollars, starting from 10."
                        .strip(), s["money"], None, f"My Little Farm ended "
                        f"the season with {s['money']} dollars!")
        opts = []
        empty = s["fields"].count(None)
        for crop, (cost, weeks, price) in self.CROPS.items():
            if empty and s["money"] >= cost:
                opts.append({"value": "plant:" + crop, "label":
                             f"Plant {crop}: costs {cost} dollars, ready in "
                             f"{weeks} weeks, sells for {price}"})
        if any(f and f["left"] <= 0 for f in s["fields"]):
            opts.append({"value": "harvest", "label": "Harvest and sell what "
                                                      "is ready"})
        opts.append({"value": "wait", "label": "Wait for next week"})
        return asking(f"{s['said']} Week {s['week']} of {self.WEEKS}. You "
                      f"have {s['money']} dollars. {self.field_words(s)}. "
                      "What will you do?".strip(), opts,
                      progress=f"Week {s['week']} of {self.WEEKS}",
                      score=s["money"])

    def answer(self, s, value, rng):
        value = str(value)
        said = []
        if value.startswith("plant:"):
            crop = value[6:]
            if crop not in self.CROPS or None not in s["fields"]:
                return
            cost, weeks, _price = self.CROPS[crop]
            if s["money"] < cost:
                return
            s["money"] -= cost
            i = s["fields"].index(None)
            s["fields"][i] = {"crop": crop, "left": weeks}
            s["said"] = f"You planted {crop} in field {i + 1}."
            return          # planting does not end the week
        if value == "harvest":
            got = 0
            for i, f in enumerate(s["fields"]):
                if f and f["left"] <= 0:
                    got += self.CROPS[f["crop"]][2]
                    s["fields"][i] = None
            s["money"] += got
            s["said"] = f"You sold your harvest for {got} dollars."
            return
        if value != "wait":
            return
        s["week"] += 1
        for f in s["fields"]:
            if f and f["left"] > 0:
                f["left"] -= 1
        roll = rng.random()
        growing = [f for f in s["fields"] if f and f["left"] > 0]
        if roll < 0.15 and growing:
            for f in growing:
                f["left"] -= 1
            said.append("A warm rain helped everything grow an extra week!")
        elif roll < 0.25 and growing:
            f = rng.choice(growing)
            f["left"] += 1
            said.append(f"Crows nibbled your {f['crop']}. They need one more "
                        "week.")
        s["said"] = " ".join(["A week went by."] + said)


# ---------- the list ----------
BUILT_IN = {}


def _add(game):
    BUILT_IN[game.key] = game


for _key, (_title, _about, _qs) in TRIVIA.items():
    _add(Quiz("trivia-" + _key, _title, _about, _qs))
_add(WordScramble())
_add(LetterGuess())
_add(NameMaker("superhero", "Your Superhero Name", "Find your superhero "
               "name from your first name and birthday month.", HERO_FIRST,
               HERO_SECOND, "The {} {}"))
_add(NameMaker("cafe", "Your Cozy Cafe Name", "What would your little cafe "
               "be called? Find out from your name and birthday month.",
               CAFE_FIRST, CAFE_SECOND, "The {} {}"))
_add(season_test())
_add(Lemonade())
_add(Farm())
_add(NumberGuess())

CATEGORY_ORDER = ["Trivia", "Word games", "Name tests and personality",
                  "Simulators", "Other fun games"]


def made_game(row_id, kind, title, about, data):
    """A game someone made, from what is saved."""
    if kind == "trivia":
        qs = [(q["q"], q["choices"][q["answer"]],
               [c for i, c in enumerate(q["choices"]) if i != q["answer"]])
              for q in data["questions"]]
        return Quiz(f"made-{row_id}", title, about, qs, rounds=len(qs),
                    shuffle_questions=False)
    results = [(r["name"], r["about"]) for r in data["results"]]
    qs = [(q["q"], [(c["text"], c["result"]) for c in q["choices"]])
          for q in data["questions"]]
    return PersonalityTest(f"made-{row_id}", title, about, results, qs)


def check_made(kind, data):
    """Check a game someone made. Returns a cleaned copy, or raises
    ValueError with words for the person."""
    def text(v, limit, what):
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"Please fill in {what}.")
        if len(v) > limit:
            raise ValueError(f"{what.capitalize()} is too long.")
        return v.strip()
    if not isinstance(data, dict) or not isinstance(data.get("questions"),
                                                    list):
        raise ValueError("Add at least one question.")
    qs = data["questions"]
    if not 1 <= len(qs) <= 30:
        raise ValueError("A game has 1 to 30 questions.")
    out = {"questions": []}
    if kind == "trivia":
        for n, q in enumerate(qs, 1):
            cs = q.get("choices") if isinstance(q, dict) else None
            if not isinstance(cs, list) or not 2 <= len(cs) <= 4:
                raise ValueError(f"Question {n} needs 2 to 4 answers.")
            ans = q.get("answer")
            if not isinstance(ans, int) or not 0 <= ans < len(cs):
                raise ValueError(f"Choose the right answer for question {n}.")
            out["questions"].append({
                "q": text(q.get("q"), 300, f"question {n}"),
                "choices": [text(c, 150, f"an answer of question {n}")
                            for c in cs], "answer": ans})
        return out
    rs = data.get("results")
    if not isinstance(rs, list) or not 2 <= len(rs) <= 6:
        raise ValueError("A personality test has 2 to 6 results.")
    out["results"] = [{"name": text(r.get("name"), 80, f"result {i} name"),
                       "about": text(r.get("about"), 400,
                                     f"what result {i} means")}
                      for i, r in enumerate(rs, 1) if isinstance(r, dict)]
    if len(out["results"]) != len(rs):
        raise ValueError("Please fill in every result.")
    for n, q in enumerate(qs, 1):
        cs = q.get("choices") if isinstance(q, dict) else None
        if not isinstance(cs, list) or not 2 <= len(cs) <= 6:
            raise ValueError(f"Question {n} needs 2 to 6 answers.")
        clean = []
        for c in cs:
            if not isinstance(c, dict) or not isinstance(c.get("result"), int) \
                    or not 0 <= c["result"] < len(rs):
                raise ValueError(f"Choose a result for every answer of "
                                 f"question {n}.")
            clean.append({"text": text(c.get("text"), 150,
                                       f"an answer of question {n}"),
                          "result": c["result"]})
        out["questions"].append({"q": text(q.get("q"), 300,
                                           f"question {n}"), "choices": clean})
    return out


def new_rng():
    return random.Random()
