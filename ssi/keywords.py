"""1,000 commercial stock-photo keywords, 10 categories x 100. depth=1 marks the fixed
200-keyword top-100 subset (the first 20 per category, deterministic)."""
from __future__ import annotations

import pandas as pd

from .settings import DATA

RAW = {
"business": """business meeting; remote work; office team; handshake; business woman; business man; teamwork; startup; brainstorming; presentation;
conference room; coworking space; job interview; leadership; success; entrepreneur; small business; business people; corporate office; video call;
office desk; laptop work; finance; accounting; marketing; sales growth; business strategy; negotiation; contract signing; customer service;
call center; team meeting; boss; employee; workplace diversity; hybrid work; home office; business travel; business lunch; office building;
skyscraper; stock market; investment; banking; money; cash; credit card; payment; ecommerce; online shopping;
retail store; shop owner; warehouse; logistics; delivery; supply chain; factory; manufacturing; construction worker; engineer;
architect; real estate; house keys; mortgage; insurance; lawyer; legal documents; tax; invoice; calculator;
spreadsheet; data analysis; business chart; growth chart; target; goal; deadline; stress at work; burnout; work life balance;
coffee break; office party; promotion; career; resume; hiring; human resources; onboarding; training; workshop;
seminar; public speaking; microphone; trade show; networking event; business card; branding; advertising; social media marketing; digital marketing""",
"food": """healthy food; family dinner; breakfast; lunch; salad; vegetables; fruit; pizza; burger; pasta;
sushi; steak; chicken; seafood; fish; soup; sandwich; bread; bakery; cake;
dessert; chocolate; ice cream; coffee; tea; smoothie; juice; wine; beer; cocktail;
restaurant; chef; cooking; kitchen; recipe; baking; barbecue; grill; picnic; brunch;
vegan food; vegetarian; plant based; organic food; farmers market; grocery shopping; supermarket; meal prep; diet; keto;
fast food; street food; food truck; takeaway; food delivery; dining table; table setting; cheese; eggs; avocado;
tomato; berries; apple; banana; lemon; spices; herbs; olive oil; rice; noodles;
tacos; curry; dumplings; ramen; pancakes; waffles; croissant; donut; cookies; cupcake;
birthday cake; wedding cake; charcuterie board; appetizer; fine dining; waiter; cafe; coffee shop; latte art; espresso;
milk; yogurt; cereal; nuts; honey; jam; snacks; popcorn; chips; holiday dinner""",
"travel": """travel; vacation; beach; tropical beach; island; ocean; sea; sunset beach; palm trees; resort;
hotel; hotel room; swimming pool; luggage; suitcase; passport; airport; airplane; flight; train station;
road trip; car travel; camper van; camping; backpacker; hiking; mountains; lake; national park; adventure;
city skyline; paris; eiffel tower; london; new york; tokyo; rome; venice; barcelona; dubai;
bali; thailand; greece; santorini; iceland; switzerland; alps; italy; spain; mexico;
cruise ship; boat; sailing; yacht; tourist; sightseeing; travel map; compass; world map; globe;
landmark; old town; street; architecture; bridge; castle; temple; desert; safari; jungle;
waterfall; canyon; northern lights; ski resort; snowboarding; winter holiday; summer holiday; family vacation; honeymoon; solo travel;
travel blogger; selfie; photographer; tour guide; map reading; hostel; airbnb; travel insurance; booking; travel agency;
landscape; countryside; village; vineyard; road; highway; bicycle tour; motorcycle trip; scenic view; travel background""",
"people": """happy people; portrait; smiling woman; smiling man; young woman; young man; senior couple; elderly woman; elderly man; teenager;
child; baby; toddler; kids playing; family; mother and child; father and son; grandparents; siblings; friends;
couple; romantic couple; wedding; bride; groom; love; hug; kiss; laughing; group of friends;
diverse group; multiethnic; crowd; people walking; people talking; man with laptop; woman with phone; student; teacher; doctor portrait;
nurse; worker; farmer; artist; musician; dancer; athlete; model; fashion model; beauty;
face closeup; eyes; hands; hair; beard; tattoo; makeup; skincare; smile; sad person;
angry person; surprised; thinking; lonely; depression; anxiety; confident woman; strong woman; women empowerment; man portrait outdoors;
lifestyle portrait; headshot; profile picture; avatar; silhouette; back view; people from above; shadow; hands holding; pointing finger;
thumbs up; peace sign; waving; celebrating; jumping; running; dancing people; party; birthday party; graduation;
pregnant woman; newborn; parenting; teenagers; millennials; gen z; disabled person; wheelchair; lgbt; pride""",
"holidays": """christmas; christmas tree; santa claus; christmas gifts; christmas dinner; christmas lights; christmas background; snowman; new year; new years eve;
fireworks; champagne toast; countdown; halloween; pumpkin; jack o lantern; costume; trick or treat; thanksgiving; turkey dinner;
easter; easter eggs; easter bunny; valentines day; heart; roses; love letter; mothers day; fathers day; birthday;
birthday balloons; gift box; party decorations; confetti; celebration; hanukkah; diwali; ramadan; eid; chinese new year;
lunar new year; lanterns; st patricks day; shamrock; fourth of july; american flag; independence day; memorial day; labor day; black friday;
cyber monday; sale banner; holiday shopping; wrapping paper; advent calendar; gingerbread; candy cane; mistletoe; wreath; ornaments;
snowflakes; winter wonderland; ugly sweater; hot chocolate; fireplace; stocking; reindeer; elf; nativity; church;
carnival; mardi gras; day of the dead; oktoberfest; holi; festival; wedding anniversary; baby shower; gender reveal; bachelorette party;
graduation party; retirement party; housewarming; back to school; summer party; pool party; beach party; garden party; tea party; dinner party;
holiday card; greeting card; season greetings; festive table; holiday decoration; christmas market; kids christmas; family christmas; christmas morning; holiday travel""",
"health": """healthy lifestyle; fitness; gym; workout; yoga; meditation; running; jogging; cycling; swimming;
weight loss; healthy eating; nutrition; vitamins; supplements; doctor; nurse; hospital; medical; healthcare;
patient; surgery; dentist; dental care; teeth; eye exam; glasses; pharmacy; medicine; pills;
vaccine; injection; hospital bed; healthy breakfast; covid; mask; virus; blood test; laboratory; scientist; research; microscope;
mental health; therapy; psychologist; stress; sleep; insomnia; relaxation; spa; massage; wellness;
self care; mindfulness; breathing; pilates; stretching; personal trainer; dumbbells; treadmill; marathon; sports;
football; basketball; tennis; soccer; golf; boxing; martial arts; crossfit; home workout; fitness app;
heart health; blood pressure; diabetes; cancer awareness; pink ribbon; elderly care; caregiver; nursing home; physiotherapy; rehabilitation;
pregnancy; fertility; ultrasound; pediatrician; child health; telemedicine; health insurance; first aid; ambulance; emergency room;
water drinking; detox; skin care; dermatology; hair loss; allergy; headache; back pain; healthy aging; hydration""",
"technology": """technology; artificial intelligence; robot; computer; laptop; smartphone; tablet; coding; programmer; software developer;
data center; server room; cloud computing; cyber security; hacker; password; data protection; blockchain; cryptocurrency; bitcoin;
virtual reality; vr headset; augmented reality; metaverse; gaming; esports; video games; drone; 3d printing; electric car;
self driving car; smart home; internet of things; 5g; network; wifi; social media; mobile app; app development; user interface;
website; web design; digital transformation; innovation; future technology; machine learning; neural network; big data; analytics; dashboard;
circuit board; microchip; semiconductor; electronics; engineering; science; space; satellite; rocket; astronaut;
solar panels; renewable energy; wind turbine; electric vehicle charging; battery; smart city; automation; industrial robot; tech startup; it support;
online meeting; video conference; zoom call; headphones; smartwatch; wearable; camera; photography equipment; podcast; streaming;
influencer; content creator; youtuber; selfie stick; online learning; e learning; digital nomad; remote team; email; notification;
chatbot; voice assistant; facial recognition; biometrics; fingerprint; qr code; contactless payment; mobile banking; fintech; digital wallet""",
"nature": """nature; forest; trees; flowers; garden; spring; summer; autumn; winter; fall leaves;
sunrise; sunset; sky; clouds; rainbow; rain; storm; lightning; snow; fog;
mountain landscape; river; lake reflection; waterfall nature; ocean waves; beach sand; desert dunes; meadow; field; wheat field;
sunflower; lavender; tulips; cherry blossom; roses garden; daisy; leaves; green leaf; moss; mushrooms;
animals; dog; cat; puppy; kitten; horse; cow; bird; eagle; owl;
butterfly; bee; fish underwater; coral reef; dolphin; whale; turtle; lion; tiger; elephant;
giraffe; zebra; bear; wolf; fox; deer; rabbit; squirrel; panda; monkey;
wildlife; pets; farm animals; insects; spider; snake; frog; parrot; penguin; polar bear;
environment; climate change; pollution; recycling; sustainability; earth; planet; ecology; green energy; tree planting;
night sky; stars; milky way; moon; full moon; galaxy; aurora; volcano; glacier; tropical forest""",
"education": """education; school; classroom; student studying; teacher in classroom; university; college; campus; graduation cap; diploma;
books; library; reading; writing; notebook; pencil; school supplies; backpack; homework; exam;
test; online class; remote learning; zoom class; tutor; homeschooling; kindergarten; preschool; children learning; science class;
chemistry; physics; biology; math; mathematics; geometry; history; geography; languages; english lesson;
art class; music lesson; piano; guitar; drawing; painting; crafts; coding for kids; robotics; stem;
lecture; professor; research student; thesis; scholarship; student loan; dormitory; study group; group project; presentation school;
blackboard; whiteboard; chalk; alphabet; numbers; abc; learning letters; puzzle; educational toys; lego;
school bus; playground; recess; lunchbox; uniform; teenager studying; exam stress; graduation ceremony; class photo; yearbook;
teacher appreciation; parent teacher meeting; special education; sign language; braille; inclusion; diversity in school; bullying; friendship school; first day of school;
e book; audiobook; podcast learning; online course; certificate; skills; knowledge; idea; light bulb; brain""",
"lifestyle": """lifestyle; home interior; living room; bedroom; bathroom; kitchen interior; cozy home; minimalist interior; home decor; plants indoor;
morning routine; morning coffee; reading book; relaxing at home; sofa; weekend; hobby; gardening; diy; home renovation;
moving house; new home; cleaning; laundry; housework; pets at home; dog walking; cat lover; family time; parenting lifestyle;
shopping; fashion; clothes; shoes; handbag; jewelry; watch; sunglasses; street style; outfit;
beauty products; cosmetics; perfume; nail art; hairstyle; barber; salon; manicure; spa day; self love;
music; concert; festival crowd; dj; vinyl records; cinema; movie night; netflix; board games; video gaming;
photography; camera lifestyle; art; painting lifestyle; crafting; knitting; sewing; pottery; cooking at home; baking at home;
road cycling; skateboarding; surfing; skiing; climbing; fishing; camping lifestyle; picnic in park; city life; urban lifestyle;
nightlife; bar; rooftop party; friends dinner; date night; romantic dinner; wedding planning; minimalism; slow living; hygge;
sustainable living; zero waste; eco friendly; van life; tiny house; luxury lifestyle; car; motorcycle; retirement; aging well""",
}

# Must be present and land in the depth subset.
REQUIRED = ["business meeting", "remote work", "healthy food", "family dinner", "christmas"]


def build() -> pd.DataFrame:
    rows, seen = [], set()
    for cat, text in RAW.items():
        kws = [k.strip().lower() for k in text.replace("\n", " ").split(";") if k.strip()]
        kws = [k for k in kws if not (k in seen or seen.add(k))]
        for i, k in enumerate(kws):
            rows.append({"keyword": k, "category": cat, "depth": int(i < 20)})
    df = pd.DataFrame(rows)
    return df


def write_keywords() -> pd.DataFrame:
    df = build()
    missing = [k for k in REQUIRED if k not in set(df["keyword"])]
    assert not missing, missing
    by_cat = df.groupby("category").size()
    print(f"{len(df)} keywords, {df['depth'].sum()} in depth subset")
    print(by_cat.to_string())
    DATA.mkdir(exist_ok=True)
    df.to_csv(DATA / "keywords.csv", index=False)
    return df
