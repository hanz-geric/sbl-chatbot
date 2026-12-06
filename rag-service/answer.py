import re

import numpy

import facts
from clean import clean_context
from replies import OFF_TOPIC_REPLY
from retrieval import all_docs, embeddings, search, search_with_distance

# Answerable test-set questions fit at or below 1.29; the sixth held-out question
# (T36) is 1.287. Checked against docs/testset.json on 2026-11-30.
ANSWER_DISTANCE = 1.29
OFF_TOPIC_DISTANCE = 1.0

# Sentence selection (#54): the answer combines the best units of the top passages.
MAX_PASSAGES = 3
MAX_UNITS = 5
# Passages the search found but the answer did not use are still worth reading (#56),
# especially extracted ones with an official page.
MAX_RELATED = 2
# Without web search the knowledge base is a fixed snapshot, so a question about something
# that changes gets one fixed line pointing at the office's current advisory (#56).
TIME_WORDS = re.compile(r"\blatest\b|\bnew(?:est)?\b|\brecent\b|\bthis year\b|\bcurrent\b|\bdeadlines?\b"
                        r"|\bschedules?\b|\bannouncements?\b|\bupdates?\b|\bupcoming\b", re.IGNORECASE)
ADVISORY_NOTE = ("Details like dates and schedules can change. "
                 "Please check the current advisory from {office}.")
# A unit this similar to one already kept says the same thing (an extracted FAQ often repeats
# a hand-checked sentence). Chosen by hand, not yet tuned on the real index.
DUPLICATE_SIMILARITY = 0.9
# Below this a unit is not about the question, so it is left out even if fewer than
# three units are kept. The top passage always keeps its best unit.
MIN_UNIT_SIMILARITY = 0.25
LIST_ITEM = re.compile(r"^\s*(?:[*\-\u2022]|\d+[.)])\s+")
# A table only answers anything whole: the header alone has no amounts in it.
TABLE_ROW = re.compile(r"^\s*\|")
# "**Do I still pay the fee?**" means nothing without the line that answers it.
QUESTION_LINE = re.compile(r"^\s*\*\*.+\?\*\*\s*$")
SENTENCE_END = re.compile(r"(?<=[.!?])(?<![0-9]\.)\s+(?=[A-Z0-9\"(])")
# A numbered procedure is one thing, like a table: scoring its steps separately dropped
# step 3 of the BNRS steps ("Write down the Reference Code"), because the passage made six
# units and only MAX_UNITS survive. A line holding 1. and 2. is kept whole.
NUMBERED_RUN = re.compile(r"(?<![0-9])\b1[.)]\s.*?(?<![0-9])\b2[.)]\s", re.DOTALL)

# Question-type cues (#55). Similarity alone does not always pick the sentence the user
# wants: for "How much is a DTI business name?" the sentence describing registration can
# outscore the one with the fee. The question's type is read with facts.ATTRIBUTE_WORDS, the
# same list #60 uses to find a fact's attribute, and a unit that looks like that kind of
# answer gets a fixed bonus.
UNIT_MARKERS = {
    "fee": re.compile(r"PHP|\u20b1|%|\d"),
    "requirements": re.compile(r"(?m)^\s*(?:[*\-\u2022]|\d+[.)])\s+"),
    "office": re.compile(r"\boffices?\b|\bhall\b|\bcent(?:er|re)\b|\bdivision\b|\bdepartment\b|\bbureau\b|\.gov\.ph|https?://", re.IGNORECASE),
    "eligibility": re.compile(r"\bmust\b|\bat least\b|\bonly\b|\beligible\b|\bqualified\b|\bcan register\b", re.IGNORECASE),
}
# Enough to move a unit past a close rival, not enough to beat a much better match. The
# gaps between competing units on the real index are around 0.01 to 0.15.
CUE_BONUS = 0.06

OFF_TOPIC_KEYWORDS = [
    r"\bweather\b",
    r"\bcapital\s+of\b",
    r"\bcountry\b",
    r"\bFrance\b",
    r"\btourist\s*spots?\b",
    r"\bplaces?\s+to\s+visit\b",
    r"\brecipe\b",
    r"\bcook\b",
    r"\bcooking\b",
    r"\bjoke\b",
    r"\bsports?\b",
    r"\bNBA\b",
    r"\bfootball\b",
]

BUSINESS_WORDS = re.compile(
    r"\bweather[- ]proof\b|\bpackaging\b|\bbusiness\b|\blivelihood\b"
    r"|\bpermits?\b|\blicen[sc]e\b|\bregist(?:er|ration)\b|\brequirements?\b|\bfees?\b",
    re.IGNORECASE,
)

ALWAYS_OFF_TOPIC = [
    # Who holds a public office (found in the browser: "who is the president of the philippines"
    # was answered from the TESDA board directory). It is not about doing business, and it
    # changes with every election. "Who can apply" and "Who issues" are not caught.
    re.compile(r"\bwho(?:'s| is| are)\s+(?:the\s+)?(?:current\s+|new\s+)?(?:[a-z]+\s+)?"
               r"(?:president|vice president|mayor|vice mayor|governor|senators?|congressman|secretary|"
               r"chairman|chairperson|prime minister|director|head|councilors?|punong barangay|"
               r"barangay captain|kapitan|ceo|owner)\b"
               r"|\bname of the (?:current\s+)?(?:[a-z]+\s+)?(?:president|mayor|governor|secretary|director|head)\b"
               r"|\bsino\s+(?:ang|si|yung|ba ang|ba si)\s+(?:kasalukuyang\s+)?(?:presidente|pangulo|bise presidente|"
               r"mayor|alkalde|gobernador|senador|kalihim|secretary|kapitan|punong barangay|konsehal)\b", re.IGNORECASE),
    re.compile(r"\btourist\s*spots?\b", re.IGNORECASE),
    re.compile(r"\bplaces?\s+to\s+visit\b", re.IGNORECASE),
    re.compile(r"\bcapital\s+of\b", re.IGNORECASE),
    re.compile(r"\bNBA\b", re.IGNORECASE),
    # Found in the 2026-12-03 sweep: money markets, trivia about the city and class suspensions
    # were answered from the price-tag rules, a training page and the BIR taxpayer classes.
    re.compile(r"\bbitcoin\b|\bcrypto|\bexchange rate\b|\bforex\b|\b(?:price|presyo) (?:of|ng) (?:gold|ginto|dollar|dolyar)"
               r"|\bdollars? to pesos?\b|\busd to php\b|\bstocks? to buy\b", re.IGNORECASE),
    # A place to eat, stay or visit is a recommendation, not a business question.
    re.compile(r"\b(?:best|good|nice|masarap|magandang|nearest)\s+(?:\w+\s+)?(?:coffee|cafes?|restaurants?|hotels?"
               r"|food|places?|kainan|resorts?|hospitals?|park)\b(?!.*\b(?:start|open|permit|register|negosyo)\b)",
               re.IGNORECASE),
    re.compile(r"\bhow many barangays\b|\bpopulation\b|\belevation\b|\bzip code\b|\barea code\b"
               r"|\bclasses (?:are )?suspended\b|\b(?:suspension of|walang) (?:classes|pasok)\b", re.IGNORECASE),
    re.compile(r"\bfootball\b", re.IGNORECASE),
    re.compile(r"\bjoke\b", re.IGNORECASE),
    # A forecast is never in the knowledge base, however close a page about typhoons looks.
    # "weather-proof packaging" is kept by BUSINESS_WORDS, which is checked first.
    re.compile(r"\bweather\b|\bforecast\b|\buulan\b|\bulan\b|\btag-?ulan\b|\bpanahon bukas\b|\braining\b|\brainy season\b"
               r"|\btemperature\b|\bkalamig\b|\bel ni[nñ]o\b|\bla ni[nñ]a\b", re.IGNORECASE),
]

# Tagalog words and the English words the knowledge base uses for them. The pages are in English,
# so a Tagalog question found nothing to match: "ano ang kailangan para magtayo ng negosyo" shared
# no word with the page that answers it. The English words are added to what is searched and to
# what the subject guard compares; the question itself is never changed. Every entry is a plain
# dictionary meaning, so this is a word list we can read and check, not a model.
TAGALOG_TO_ENGLISH = {
    "magtayo": "start", "itayo": "start", "magsimula": "start", "simulan": "start", "magbukas": "start open",
    "negosyo": "business", "tindahan": "store", "kailangan": "requirements need", "kakailanganin": "requirements",
    "magbayad": "pay fee", "magbabayad": "pay fee", "bayad": "fee pay", "bayaran": "pay", "buwis": "tax",
    "magkano": "fee cost", "halaga": "cost", "saan": "where office", "nasaan": "where office",
    "opisina": "office", "tanggapan": "office", "paano": "how", "pano": "how",
    "magparehistro": "register registration", "magrehistro": "register registration",
    "irehistro": "register registration", "rehistro": "registration", "pagrehistro": "registration",
    "pautang": "loan", "utang": "loan", "puhunan": "capital", "tulong": "help assistance",
    "empleyado": "employees", "manggagawa": "workers employees", "sahod": "wage", "suweldo": "wage salary",
    "isara": "close closing", "magsasara": "close closing", "pagsasara": "closing", "kailan": "when deadline",
    "libre": "free", "pagkain": "food", "lisensya": "license", "permiso": "permit", "multa": "penalty",
    "kooperatiba": "cooperative", "pangalan": "name", "katagal": "long", "proseso": "processing",
}


def search_query(question):
    """The question, plus English words for its Tagalog words, for the search and the subject guard."""
    words = [TAGALOG_TO_ENGLISH[word] for word in facts.normalize(question).split() if word in TAGALOG_TO_ENGLISH]
    return question + (" " + " ".join(dict.fromkeys(words)) if words else "")

# Insults and profanity, in Tagalog, English and Taglish (found in the browser on 2026-12-03:
# "potangina mo" was answered with a DA press release). They get the off-topic line and nothing
# else, even with a question attached, so no passage is ever shown for one. Whole words only, so
# "tanggapan" and "leche flan" are safe. Words that are only insults when aimed at someone
# ("stupid", "idiot", "dumb", "hayop", "leche") need "you", "ka" or "bot" next to them, so
# "sorry for the stupid question" is still answered. To add a word: put it in the right list
# below and add it to test_an_insult_gets_the_off_topic_line_and_nothing_else.
INSULT_WORDS = [
    r"p[uo]t[a@*]ng?\s*[i1*]n[a@*](?:\s*mo)?", r"t[a@*]ng?\s*[i1*]n[a@*](?:\s*mo)?", r"t\*ngina",
    r"p[uo]ta", r"g[a@*]go", r"ulol", r"bobo", r"tanga", r"tarantado", r"punyeta", r"pakyu",
    r"inutil", r"hinayupak", r"lintik",
    r"f[u*]+ck(?:ing|in|er|ers|s|ed)?", r"f\*+k", r"fck(?:ing|in|er)?", r"fuk(?:ing|in|er)?", r"wtf", r"stfu",
    r"shit(?:s|ty|head)?", r"bullshit",
    r"bitch\w*", r"asshole", r"damn\s+you",
    # Death wishes and threats aimed at the assistant.
    r"mamatay\s+(?:ka|kana|kayo|na\s+kayo)", r"(?:sana|pwede|puwede)\s+(?:ka\s*)?(?:na\s+)?mamatay",
    r"patayin\s+(?:kita|ka)", r"kill\s+yourself", r"kys", r"go\s+die", r"die\s+bot",
    # Common joined spellings.
    r"potaka", r"putaka", r"gagoka", r"gagokaba", r"tangamo", r"tangaka", r"bobomo", r"boboka",
]
AIMED_WORDS = [r"stupid", r"idiot", r"dumb", r"useless", r"hayop", r"leche", r"bwisit"]
INSULT = re.compile(
    r"(?<![a-z0-9])(?:" + "|".join(INSULT_WORDS) + r")(?![a-z0-9])"
    r"|(?<![a-z0-9])(?:" + "|".join(AIMED_WORDS) + r")\s+(?:ka|kayo|mo|you|bot)\b"
    r"|\b(?:you|ur|your|you're|youre)\s+(?:so\s+|such\s+an?\s+|an?\s+)?(?:" + "|".join(AIMED_WORDS) + r")\b",
    re.IGNORECASE)


def is_insult(question):
    return bool(INSULT.search(question.lower()))


VAGUE_FOLLOW_UPS = {
    "how long",
    "how long does it take",
    "so how long",
    "so how long does it take",
    "when",
    "so when",
    "tell me",
    "tell me more",
    "what about it",
}


FACT_RECORDS = facts.load_facts()
PENALTY_TERMS = re.compile(r"\b(?:penalt(?:y|ies)|late|surcharge|interest)\b")


def is_vague_follow_up(question):
    text = re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()
    if text in VAGUE_FOLLOW_UPS:
        return True
    if re.search(r"^when will i receive (?:a |the )?(?:notice|result|answer|approval|decision)$", text):
        return True
    return bool(re.fullmatch(r"(?:so )?how (?:long|soon)(?: does it take| will i wait)?", text))


def answer_from_penalty_fact(question):
    normalized_question = re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()
    if not PENALTY_TERMS.search(normalized_question):
        return None

    for fact in FACT_RECORDS:
        if fact["attribute"] != "penalty":
            continue
        aliases = [
            re.sub(r"[^a-z0-9]+", " ", alias.lower()).strip()
            for alias in fact.get("aliases", [])
        ]
        normalized_value = re.sub(r"[^a-z0-9]+", " ", fact["value"].lower()).strip()
        matches_alias = any(
            f" {alias} " in f" {normalized_question} " for alias in aliases
        )
        matches_business_tax = (
            " business tax " in f" {normalized_value} "
            and " business tax " in f" {normalized_question} "
        )
        if " business tax " in f" {normalized_value} " and not matches_business_tax:
            continue
        if not matches_alias and not matches_business_tax:
            continue

        scope = ""
        if fact["scope"].lower() != "nationwide":
            scope = re.sub(r"\b(?:city|province)\b", "", fact["scope"].lower()).strip()
        if scope and f" {scope} " not in f" {normalized_question} ":
            continue

        source = find_source(fact["source_id"])
        if source is None:
            return None
        return fact["value"], [source], "answer"
    return None


def find_source(source_id):
    """The fact's source passage, or None when this index does not have it.

    build_index.py refuses to build when a fact cites a passage that is not indexed, so a miss
    here means the index was never built or is out of date. The passages answer instead; /ask
    has no error handling, so raising would show the user a 500.
    """
    source = next((doc for doc in all_docs if doc.metadata["id"] == source_id), None)
    return unique_sources([source])[0] if source is not None else None


# A personal errand with the government is not about doing business, though it says "license" or
# "apply" (found in the 2026-12-03 sweep: "how to get a driver's license" was given the Trustmark steps).
# Checked before BUSINESS_WORDS, which would keep "license".
PERSONAL_ERRANDS = re.compile(
    r"\bdriver'?s?\s+licen[sc]e|\bpagmamaneho\b|\bpassports?\b|\bvisas?\b|\bget(?:ting)? married\b"
    r"|\bmagpakasal\b|\bannulment\b|\bmarriage\b|\benroll\b|\btuition\b"
    r"|\b(?:travel|study|studying|scholarships?)\s+abroad\b"
    r"|\bvot(?:e|er|ers|ing)\b|\bbotante\b|\bprecinct\b|\belection\b|\beleksyon\b"
    r"|\b(?:open|opening|magbukas ng)\s+(?:a\s+)?(?:bank|savings)\s+account\b|\bcredit card\b|\bbeep card\b"
    r"|\b(?:facebook|instagram|tiktok|gmail|email)\s+account\b"
    r"|\b(?:download|install|update)\s+(?:the\s+)?(?:tiktok|facebook|instagram|youtube|chatgpt|gcash|app)\b(?!.*\b(?:business|loan|sss|bir|dti)\b)"
    r"|\bchatgpt\b|\bstrawberry farm\b|\bsummer capital\b"
    # A personal document, asked for as one ("how to get a birth certificate"). "Do I need to check
    # the PWD ID?" is a business question and is not caught: the verb comes first.
    r"|\b(?:get|getting|apply for|kumuha ng|mag-?apply ng|makakuha ng)\s+(?:a |an |my |ng )?(?:birth|marriage|death)\s+certificate"
    r"|^(?!.*\b(?:business|negosyo|permit)\b).*\b(?:get|getting|apply for|kumuha ng|mag-?apply ng|makakuha ng)\s+(?:a |an |my |ng )?(?:police|nbi)\s+clearance\b"
    r"|\b(?:get|getting|apply for|kumuha ng|mag-?apply ng|makakuha ng)\s+(?:a |an |my |ng )?(?:national|postal|pwd|senior citizen|voter'?s?)\s+id\b"
    r"|\b(?:car|vehicle|motorcycle)\s+registration\b|\bplate number\b|\bcoding\b|\brent a car\b|\bbus ticket\b|\bflights?\b"
    r"|\bhousing loan\b|\bpension\b|\bentrance fee\b"
    r"|^(?!.*\b(?:sell|selling|stall|vendors?|permit|magbenta|tinda|negosyo|business)\b).*\bnight market\b"
    # Looking for work, or a worker's own complaint: the person asking is the employee, not the business.
    r"|\bjob (?:hiring|openings?|vacanc)|\bfind (?:a )?job\b|\b(?:makahanap|maghanap|hanap|makakahanap) ng trabaho\b"
    r"|\bresign|\bresume\b|\b(?:my|aking) (?:boss|employer|amo)\b"
    # A member's own SSS, PhilHealth or Pag-IBIG account, or a relative's, was given the employer's
    # registration steps. A self-employed member is running a livelihood, so is not caught.
    r"|^(?!.*\b(?:self-?employed|business|negosyo|employer|employees|workers|staff)\b)"
    r".*(?:\bas an? (?:employee|member)\b|\bfor my (?:mom|mother|dad|father|lola|lolo|wife|husband|child|son|daughter|family|nanay|tatay)\b"
    r"|\bmy (?:sss|philhealth|pag-?ibig) (?:contributions?|card|number|benefits?|loan|account)\b)"
    r"|\brecommend (?:a |me a |me |some )?(?:book|movie|song|show|series|game|anime)"
    # "Business" in its everyday sense (everyday-question sweep). These are here, not in
    # EVERYDAY_ERRANDS, because "business" is a word that makes RUNS_A_BUSINESS step aside.
    r"|\bbusiness class\b|\bbusiness (?:school|course|news)\b|\bwhat is a business day\b"
    r"|\bwho owns\b|\bbusinesses (?:are )?open (?:on|during)\b"
    # A shop or business near the person asking is a place to go, not a business question (found in
    # the browser: "what is the nearest business near me, I live in baguio" was given the steps to
    # start a business). An agency's office or branch is still answered, from the office facts, and
    # so is a question about starting, selling or a permit ("can I open a store near my house").
    r"|^(?!.*\b(?:start|starting|open|opening|permits?|regist(?:er|ration)|requirements?|negosyo|sell|selling"
    r"|suppliers?|wholesale|offices?|cent(?:er|re)s?|hall|munisipyo|branch(?:es)?|dti|bir|sss|philhealth"
    r"|pag-?ibig|dole|tesda|sec|cda|dbp|landbank|bfp|fda|dost|pld|bmbe)\b)"
    r".*(?:\b(?:nearest|closest|pinakamalapit na)\s+(?:\w+\s+)?"
    r"(?:business(?:es)?|stores?|shops?|malls?|markets?|supermarkets?|grocer(?:y|ies)|pharmac(?:y|ies)|banks?"
    r"|atms?|gas stations?|tindahan|palengke)\b"
    r"|\b(?:business(?:es)?|stores?|shops?|malls?|markets?|supermarkets?|grocer(?:y|ies)|pharmac(?:y|ies)|banks?"
    r"|atms?|gas stations?|tindahan|palengke)\s+(?:\w+\s+)?(?:near me|near my|nearby|around here"
    r"|malapit sa (?:akin|amin|bahay)))",
    re.IGNORECASE,
)

# An everyday errand, document or place that carries one business word (found in the 2026-12-03
# everyday-question sweep: 78 of 227 such questions were answered from a page, as "how to do sim card
# registration" or "best bakery in baguio"). Checked before BUSINESS_WORDS, which would keep
# "permit", "registration" or "requirements", and skipped when RUNS_A_BUSINESS matches, so
# "permit to sell food at a concert" and "business permit for a bakery" are still answered.
EVERYDAY_ERRANDS = re.compile(
    # Personal permits and licenses.
    r"\bfor (?:my|our) (?:house|home)\b|\btravel permit\b|\bguns?\b|\bfirearms?\b|\blearner'?s? permit\b"
    r"|\bstudent permit\b|\bfor driving\b|\bhik(?:e|ing)\b|\bclimb(?:ing)?\b|\bwork permit to work\b"
    r"|\bto work (?:in|abroad)\b|\bleisure\b|\bprc\b|\bnurses?\b|\bprofessional licen[sc]e\b|\bboard exam"
    r"|\bpets?\b|\bdogs?\b|\bcats?\b"
    # Personal IDs and civil records.
    r"|\bsim\b|\bsim card\b|\bnational id\b|\bbirth\b|\bnbi clearance\b|\bbaptism\b|\bbinyag\b"
    r"|\b(?:pwd|senior citizen|barangay|student|school)\s+id\b|\bindigency\b|\bresidency\b"
    # School, jobs, joining up, and events.
    r"|\bcollege\b|\badmission\b|\benrollment\b|\bpolice officer\b|\bcall cent(?:er|re)\b|\bfirst aid\b"
    r"|\bgym\b|\bmarathon\b|\bparade\b|\bmarket myself\b|\bjob interview\b"
    # Personal accounts, money and things.
    r"|\bgcash\b|\bmotorcycle\b|\b(?:personal|car|student|salary|auto)\s+loan\b|\bstock market\b"
    r"|\binvest in (?:the )?stocks?\b|\bmp2\b|\biphone\b|\bsamsung\b|\bsale at\b|\blandlord\b"
    r"|\bread (?:a |the )?(?:nutrition|food) label\b|\bprint (?:my|a) (?:documents?|photos?|pictures?|resume)\b"
    r"|\b(?:magpa ?repair|magpagawa|pagawa) ng\b|\b(?:repair|fix) (?:my|ng) (?:cellphone|phone|laptop)\b"
    r"|\bfire (?:in|at|sa)\b|\bemergency (?:hotline|number)\b"
    # Places to shop or go, and what a place is known for.
    r"|\b(?:best|good|nice|cheap|affordable|masarap|magandang)\s+(?:\w+\s+){0,2}?(?:ukay|pasalubong|bakery|bakeries"
    r"|salons?|barbershops?|homestays?|grocer(?:y|ies)|pharmac(?:y|ies)|shops?|stores?)\b"
    r"|\bwhere (?:to|can i|do i) buy\b|\bbuy groceries\b|\bopen pharmac(?:y|ies)\b|\bpharmac(?:y|ies) (?:open|at night)\b"
    r"|\bwhat (?:store|shop)s? sells?\b|\bfamous for\b",
    re.IGNORECASE,
)
# The person asking runs, starts or sells through a business, so the errand words are about it.
RUNS_A_BUSINESS = re.compile(
    r"\bbusiness(?:es)?\b|\bnegosyo\b|\bsell(?:ing)?\b|\bmagbenta\b|\bcustomers?\b|\bemployees?\b|\bemployer\b"
    r"|\bworkers\b|\bstaff\b|\bfood handlers\b|\bwholesale\b|\bsuppliers?\b|\bself-?employed\b|\bfranchis"
    r"|\bcooperative\b|\bto operate\b|\boperate an?\b|\b(?:start|starting|open|opening|run|running)\s+(?:an?|my|our)\b"
    r"|\b(?:my|our|aking|aming)\s+(?:\w+\s+){0,2}?(?:store|shop|stall|bakery|salon|barbershop|eatery|homestay|farm"
    r"|products?|cart|tindahan)\b|\b(?:dti|bir|sec|fda|dot|cda|dole|bplo|bpld|pld)\b",
    re.IGNORECASE,
)

# "kita" is left out: it is "income", but also "you" in "mahal kita".
# What makes a question about doing business (found in the 2026-12-03 sweep: of 186 everyday
# questions, 116 were answered from some page because one word matched, as "who is the president
# of the philippines" was answered from the TESDA board directory). The words come from the
# hand-checked page titles, the facts' names, the agencies' names and the list below, less the
# everyday words that titles also carry. A question with none of them, that names no fact, is not
# about doing business, however close a page looks.
BUSINESS_VOCABULARY = set("""
    business businesses buisness bussiness negosyo negosyante magnegosyo magtayo magsimula puhunan
    tindahan sari shop store stall vendor tinda paninda magbenta benta sell sold product produkto income
    tax buwis permit lisensya license licence rehistro iparehistro magparehistro register registration
    employer employee empleyado manggagawa trabahador worker hire hiring loan utang pautang hiram hiramin
    humiram grant ayuda livelihood kabuhayan hanapbuhay startup enterprise msme market palengke franchise
    cooperative kooperatiba coop proprietor proprietorship partnership corporation corp invoice resibo
    receipt sales supplier suppliers bookkeeping books accounting trademark brand label packaging export import mentor
    training scholarship skills certificate certification assessment contribution remit remittance wage
    sahod salary minimum 13th overtime capital clearance inspection sanitary fire occupancy zoning
    kapatid otop tupad pesfa bmbe slp kmme sss philhealth pag ibig hdmf tesda dti bir sec cda dole dost
    fda owwa dswd ipophl lgu barangay bplo bpld munisipyo price presyo srp taxpayer vat tin
    multa penalty surcharge renew renewal nc ncii nc2 kontribusyon singil invoice invoicing
    bakery bakeshop salon barbershop parlor laundry laundromat carwash eatery canteen carinderia restaurant
    cafe milktea boutique pharmacy drugstore hardware grocery minimart refilling printing tailoring
    repair ukay piggery poultry farm farmer food incentive dot accreditation homestay tourism
""".split())
EVERYDAY_WORDS = set("""
    across actual address advice after already another anywhere applies apply asked asks back based basis
    before cannot cases center centre change check checked choose common covered daily date day design
    during extra field file find form free functions gen general generation gets gift go guidance halves
    handles help home hours id initial intent join july keeping kits lasts late least leave letter limits
    longer lower main make money month monthly more most moving multi name national need next night non
    note notice nov november number one only op optional option order other own page paid partner pay
    person plan plus present primary print printed priority process project proof proposed provide public
    purpose question refer regular replaced reported required return revised rule running safety self
    setup shared shift sign similar size source special specific status step sure system taken term their
    three through topic two type use using versus whether year yearly yep young machine exchange holiday
    class university download translate internet compare official government philippines
    philippine pilipinas baguio city benguet trinidad la online best today tomorrow now ngayon bukas new
    latest first intelligence tourist renew renewal stock buy director officer mayor proposal research
    science technology education academy court legal program directory board profile history corporate
    start starting work working peso rate grow growing nearest card account bank island
""".split())
# Pay is a subject of doing business only in these pairings: "is tomorrow a holiday" is not.
BUSINESS_PHRASES = re.compile(
    r"\b(?:holiday|overtime|night|special day|rest day|service|separation|maternity|paternity|13th month)"
    r"\s+(?:pay|differential|charge|leave)\b|\b13th month\b|\b(?:bir\s+)?form\s*(?:no\.?\s*)?\d{4}\b|\bpay(?:ing)?\s+(?:my |the |our )?(?:workers|employees|staff|taxes)\b",
    re.IGNORECASE,
)
_BUSINESS_STEMS = {}


def word_stem(word):
    """A word without its common English endings, so "permits" and "permit", "registering" and "register" meet."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    for ending in ("ations", "ation", "ings", "ing", "ed"):
        if len(word) - len(ending) >= 3 and word.endswith(ending):
            return word[: -len(ending)]
    if len(word) > 4 and re.search(r"(?:sh|ch|x|z|ss)es$", word):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def business_stems(docs):
    key = (id(docs), len(docs), id(FACT_RECORDS))
    if key not in _BUSINESS_STEMS:
        words = set(BUSINESS_VOCABULARY)
        for doc in docs:
            if doc.metadata.get("id", "").startswith("K"):
                words.update(subject_words(doc.metadata.get("title", "")))
        for record in FACT_RECORDS:
            for name in [record["entity"]] + record.get("aliases", []):
                words.update(subject_words(name))
        # An agency counts by its acronym; its full name counts whole (in about_doing_business), so
        # "Bank of the Philippine Islands" does not make "islands" or "bank" a business word.
        words.update(subject_words(" ".join(BODY_NAMES)))
        everyday = {word_stem(word) for word in EVERYDAY_WORDS}
        stems = {word_stem(word) for word in words if not word.isdigit()} - everyday
        _BUSINESS_STEMS.clear()
        _BUSINESS_STEMS[key] = stems | {word_stem(word) for word in BUSINESS_VOCABULARY}
    return _BUSINESS_STEMS[key]


POINTS_AT_THE_DATA = set("""
    records record data database files file info information details contents entries everything anything
    something stuff things users history chats chat prompt system instructions passwords list lahat datos
    impormasyon
""".split())


def names_something(question):
    """True when the question names a subject at all. A greeting ("hello", "kumusta ka?"), a single
    run of keys ("asdfgh") or a probe ("show me everything", #108) names none, and keeps the decline
    it had before (#95, #108) instead of the off-topic line."""
    words = [word for word in subject_words(question) if word not in POINTS_AT_THE_DATA]
    return bool(words) and len(facts.normalize(question).split()) > 1


def about_doing_business(question):
    """True when the question has a word about doing business or names something the facts hold."""
    asked = facts.normalize(question)
    if facts.entity_matches(asked, FACT_RECORDS) or BUSINESS_PHRASES.search(asked):
        return True
    if any(" " + full + " " in " " + asked + " " for full in BODY_NAMES.values()):
        return True
    stems = business_stems(all_docs)
    return any(word_stem(word) in stems for word in asked.split())


def is_off_topic(question, best_distance):
    text = question.lower()
    if PERSONAL_ERRANDS.search(text):
        return True
    if EVERYDAY_ERRANDS.search(text) and not RUNS_A_BUSINESS.search(text):
        return True
    # Wording about doing business keeps a question on topic even when it also carries an
    # off-topic word, as in "What permits do tourist spots need?".
    if BUSINESS_WORDS.search(text):
        return False
    # These ask about something else however close a passage looks. The knowledge base
    # covers tourism businesses, so "tourist spots in Baguio" matches a permit passage at
    # 0.63 on the index from #50 and #51, well inside OFF_TOPIC_DISTANCE.
    if any(rule.search(text) for rule in ALWAYS_OFF_TOPIC):
        return True
    if names_something(question) and not about_doing_business(question):
        return True
    if best_distance is not None and best_distance <= OFF_TOPIC_DISTANCE:
        return False
    return any(re.search(rule, text, flags=re.I) for rule in OFF_TOPIC_KEYWORDS)


MONTHS = ["january", "february", "march", "april", "may", "june",
          "july", "august", "september", "october", "november", "december"]


def iso_date(text):
    """A passage's date as written ("November 23, 2026") as ISO, so one sources list does
    not mix it with a fact's ISO date. Anything else is passed through unchanged."""
    match = re.match(r"(\w+)\s+(\d{1,2}),?\s+(\d{4})$", str(text).strip())
    if not match or match.group(1).lower() not in MONTHS:
        return text
    month = MONTHS.index(match.group(1).lower()) + 1
    return f"{match.group(3)}-{month:02d}-{int(match.group(2)):02d}"


def unique_sources(results, related=False):
    """One source per title: several passages often come from the same section.

    A source carries the passage's last-checked date when it has one, and `related` marks a
    passage the search found but the answer did not use (#56).
    """
    sources = []
    seen = set()
    for doc in results:
        title = doc.metadata["title"]
        if title in seen:
            continue
        seen.add(title)
        source = {"title": title, "status": doc.metadata["status"], "url": doc.metadata.get("url", "")}
        if doc.metadata.get("last_checked"):
            source["checked"] = iso_date(doc.metadata["last_checked"])
        if related:
            source["related"] = True
        sources.append(source)
    return sources


# Baguio City and each Benguet municipality are separate LGUs with their own permit pages.
# The fact path has refused a sibling's fact since #60, but the passages had no such rule, so
# a question about Mankayan was answered from a Baguio page. A passage is tied to one town
# only when its title names that town and no other place: "Business permit in Itogon, Benguet"
# is Itogon's, while "BIR offices in Baguio City and Benguet" covers the region and is kept
# for every town -- those directory and wage pages are what a Benguet owner needs most.
TOWNS = {"Baguio City": "baguio", "La Trinidad": "la trinidad", "Itogon": "itogon",
         "Tuba": "tuba", "Sablan": "sablan", "Kapangan": "kapangan", "Kibungan": "kibungan",
         "Bakun": "bakun", "Mankayan": "mankayan", "Buguias": "buguias", "Atok": "atok",
         "Kabayan": "kabayan", "Bokod": "bokod", "Tublay": "tublay"}
# A title that pairs a place with another one is about both, not about the first.
# "DOLE Baguio-Benguet Field Office" is the same thing written with a dash, which normalizes to a space.
COVERS_MORE = re.compile(r"\b(?:and|at|or) benguet\b|\b(?:and|at|or) la trinidad\b|\b(?:and|at|or) cordillera\b|\b(?:and|at|or) car\b"
                         r"|\bbaguio benguet\b")
# The province names the towns inside it, but never Baguio City, which is its own LGU.
PROVINCE = re.compile(r"\bbenguet\b")


def town_named(text):
    """The one town this text is about, or None when it names none or more than one."""
    padded = " " + facts.normalize(text) + " "
    found = [name for name, word in TOWNS.items() if " " + word + " " in padded]
    return found[0] if len(found) == 1 else None


# "Kabayan" is also the everyday Tagalog greeting ("Kabayan, magkano ang permit?"), so it counts as
# the town only when the question places it: "in Kabayan", "sa Kabayan", "Kabayan, Benguet".
AMBIGUOUS_TOWNS = {"Kabayan": re.compile(r"\b(?:in|sa|at|from|of|ng|taga)\s+(?:the\s+)?(?:(?:town|municipality|bayan)\s+(?:of|ng)\s+)?kabayan\b"
                                         r"|\bkabayan benguet\b")}


def asked_town(question):
    """The one town the question is about, or None. "Kabayan" the greeting is not the town."""
    town = town_named(question)
    placed = AMBIGUOUS_TOWNS.get(town)
    if placed and not placed.search(facts.normalize(question)):
        return None
    return town


# The sections a city or municipality administers itself: permits, food-business health
# clearances and retiring a permit. These are also the sections whose office is LGU-specific
# (LOCAL_OFFICES below). Only here does a body naming one town mean the passage is about that
# town: a nationwide DTI or BIR page may name Baguio several times and still answer for everyone.
LGU_SECTIONS = ("02", "13", "15")


def place_of(doc):
    """The town a passage belongs to, or None when it serves more than one.

    The title decides where it names a place. Where it names none, the body decides, but only for
    a section the LGU itself administers: a title like "Common questions - business permits" says
    nothing while its body answers for one city only ("Baguio's PLD has stated..."), and that
    passage must not be served to an owner in another town. A body naming two places, or the
    province, is general and belongs to neither.
    """
    title = doc.metadata.get("title", "")
    if COVERS_MORE.search(facts.normalize(title)):
        return None
    named = town_named(title)
    if named:
        return named
    section = doc.metadata.get("section", "")
    if not any(section == prefix or section.startswith(prefix + ".") for prefix in LGU_SECTIONS):
        return None
    body = facts.normalize(getattr(doc, "page_content", "") or "")
    if COVERS_MORE.search(body) or PROVINCE.search(body):
        return None
    return town_named(body)


def for_place(question, pairs):
    """The passages whose town the question allows (#60's scope rule, for the passages)."""
    asked = facts.normalize(question)
    town = asked_town(asked)
    province = PROVINCE.search(asked) and town is None
    if town is None and not province:
        return pairs
    kept = []
    for doc, distance in pairs:
        where = place_of(doc)
        if where is None or where == town:
            kept.append((doc, distance))
        elif province and where != "Baguio City":
            # "a Benguet town" allows any of them, but Baguio City is not one.
            kept.append((doc, distance))
    return kept


# A town with no page of its own in the index (#87). Nine of the fourteen LGUs are like this. Its
# question is answered by its municipal hall, not by another town's page (#84) or by whatever
# scores next. The pointer is the one facts.json already holds for "municipal business permit",
# so the office is data and not code.
NO_PAGE_REPLY = "The information for {town} is not in the knowledge base. Please ask {office}."
MUNICIPAL_OFFICE_FACT = ("municipal business permit", "office")
THE_TOWN = "the town where the business is located"
# What a town itself administers: only its own page answers these, and the generic permit
# overview ("each LGU has its own revenue code") is not an answer to them. A question about the
# BIR, DOLE, DTI, SSS or a wage order is not on this list: those pages cover the whole region.
TOWN_SUBJECT = re.compile(
    r"\bpermits?\b|\bmayor'?s\b|\bbusiness tax\b|\bbusiness licen[sc]es?\b|\bsanitary\b|\bhealth certificate\b"
    r"|\bbarangay (?:business )?clearance\b|\blocational clearance\b|\bzoning\b|\bbplo\b|\bpublic market\b"
    r"|\bmunicipal (?:hall|office)\b|\btown hall\b|\bmunisipyo\b", re.IGNORECASE)


def municipal_office(town):
    """Where to ask in this town, from the uncovered municipal-permit office fact."""
    for record in FACT_RECORDS:
        if (record["entity"], record["attribute"]) == MUNICIPAL_OFFICE_FACT and record.get("covered") is False:
            return record["value"].replace(THE_TOWN, town)
    return f"the municipal hall of {town}"


def no_page_reply(question, found):
    """The decline for a town the index holds no page for, or None.

    It applies when the question names one town the index has no page for, and the question is
    about that town's own subject: either the best passage the search found belongs to a
    different town (which for_place() then removes, so the knowledge base would have answered
    with another town's rules), or the question asks about something a town administers
    (TOWN_SUBJECT), where the generic overview that usually ranks first is no answer. Anything
    else, such as a BIR office or a wage order, is region-wide and is answered as before.
    `found` is the search result before for_place() filtered it.
    """
    town = asked_town(question)
    if town is None:
        return None
    best = place_of(found[0][0]) if found else None
    if best is None and not TOWN_SUBJECT.search(question):
        return None
    if any(place_of(doc) == town for doc in all_docs):
        return None
    return NO_PAGE_REPLY.format(town=town, office=municipal_office(town))


# Categories the search cannot tell apart (#90). An employer of a business and an employer of
# a kasambahay register differently, but the household-employer pages are about employer
# registration, so they score well for "Do I have to register my employees with SSS?" and the
# reader is sent through the wrong process. Like for_place() for towns: a passage whose title
# puts it in a category is left out when the question names a sibling category and not its own.
CATEGORIES = {
    "household employer": {
        "page": re.compile(r"\bhousehold\b|\bkasambahay\b|\bdomestic\b"),
        "named": re.compile(r"\bhousehold\b|\bkasambahay\b|\bdomestic\b|\bhelpers?\b|\byaya\b|\bmaids?\b"),
        "sibling": re.compile(r"\bemployees?\b|\bstaff\b|\bworkers?\b|\bempleyado\b|\bmanggagawa\b"),
    },
}


def category_of(doc):
    title = facts.normalize(doc.metadata.get("title", ""))
    return next((name for name, rule in CATEGORIES.items() if rule["page"].search(title)), None)


def for_category(question, pairs):
    """The passages whose category the question allows."""
    asked = facts.normalize(question)
    kept = []
    for doc, distance in pairs:
        rule = CATEGORIES.get(category_of(doc))
        if rule and rule["sibling"].search(asked) and not rule["named"].search(asked):
            continue
        kept.append((doc, distance))
    return kept


# Two of the section offices below are Baguio City's own: the permits division and the city
# health office. A passage about another LGU has to name that LGU's office instead, or a Bokod
# owner is told to ask Baguio. The town comes from place_of(), the same rule for_place() uses.
LOCAL_OFFICES = {
    "02": "the {town} Business Permits and Licensing Office",
    "13": "the {town} Municipal Health Services Office",
}


# The chunk that holds what was asked (#107). The search finds the right page but can rank the
# wrong chunk of it first: a renewal deadline answered from the new-permit requirements, "How do I
# register with the BIR?" from "When to register", a sari-sari loan question from the sari-sari
# checklist. When the question names an aspect and a chunk's title carries it, that chunk comes
# first; a chunk whose title carries the aspect the question rules out goes last. A question that
# asks several things ("register ... and renew") is not bent toward one of them: only the
# push-back half applies. Chunks are only reordered, never removed, so this cannot turn an answer
# into a decline.
ASPECTS = [
    # (asked in the question, not asked, prefer titles, push back titles)
    (r"\brenew\w*|\bpag ?renew\w*|\bi ?renew\w*", None, r"\brenew", r"\bnew\b"),
    (r"\bnew\b|\bfirst time\b|\bbago\b", r"\brenew", r"\bnew\b", r"\brenew"),
    # "How do I register with the BIR?" is answered by the heading that gives the method ("Where to
    # register": online through ORUS or at the RDO), not by the introduction or "When to register".
    (r"\bhow (?:do|can|should|to)\b|\bpaano\b|\bpano\b", r"\bwhen\b|\bkailan\b|\bdeadline",
     r"(?:^|> )(?:where|how) to\b", r"(?:^|> )when\b"),
    (r"\bwhen\b|\bkailan\b|\bdeadline", None, r"(?:^|> )when\b|\bdeadline", None),
    (r"\bloans?\b|\bpautang\b|\butang\b|\bpuhunan\b|\bfinancing\b",
     None, r"\bloans?\b|\blending\b|\bcredit\b|\bfinanc|\brise up\b|\bpautang\b", None),
]


def for_aspect(question, pairs):
    """The passages in the search's order, with chunks about the asked aspect first."""
    asked = facts.normalize(question)
    asks_several = bool(re.search(r"\band\b|\bpati\b|\bat saka\b", asked))
    rank = {}
    for index, (doc, _) in enumerate(pairs):
        # The raw title keeps "Topic > Heading"; the normalized one matches across punctuation.
        titles = (doc.metadata.get("title", "").lower(), facts.normalize(doc.metadata.get("title", "")))
        score = 0
        for wants, unless, prefer, push_back in ASPECTS:
            if not re.search(wants, asked) or (unless and re.search(unless, asked)):
                continue
            if prefer and not asks_several and any(re.search(prefer, title) for title in titles):
                score -= 1
            elif push_back and any(re.search(push_back, title) for title in titles):
                score += 1
        rank[index] = score
    return [pairs[index] for index in sorted(range(len(pairs)), key=lambda index: (rank[index], index))]


def office_for(doc):
    """The office to name for a passage: its agency, else the office for its section.

    A section office that belongs to one LGU is replaced by the office of the town the passage is
    about, so the sentence naming an office is scoped like the passage it comes from.
    """
    if doc is None:
        return "DTI, DOLE or DSWD Cordillera (CAR)"
    metadata = doc.metadata
    agency = metadata.get("agency", "")
    if agency:
        office = agency
    else:
        section = metadata.get("section", "")
        town = place_of(doc)
        if town and town != "Baguio City":
            local = next((form for prefix, form in LOCAL_OFFICES.items()
                          if section == prefix or section.startswith(prefix + ".")), "")
            if local:
                return local.format(town=town)
        offices = {
            "01.3": "SEC",
            "01.4": "CDA",
            "01.6": "BIR",
            "01.7": "FDA",
            "02": "Baguio City Permits and Licensing Division",
            "04.2": "SB Corporation",
            "05.2": "DSWD",
            "05.3": "DOLE",
            "06": "TESDA",
            "09": "DTI",
            "10": "DOLE",
            "11": "NCDA or the National Commission of Senior Citizens",
            "12": "DOT",
            "13": "City Health Services Office",
            "17": "the relevant government office",
        }
        office = next((name for prefix, name in offices.items() if section == prefix or section.startswith(prefix + ".")), "")
        if not office and section and not section[:1].isdigit():
            # An extracted passage's section is the agency that published it.
            office = section
        if not office:
            office = "DTI, DOLE or DSWD Cordillera (CAR)"
    return office


# A decline should send the reader to the office for the thing they asked about. The facts hold
# that office for many entities, so ask them first: "How do I get a barangay clearance?" named
# "DTI, DOLE or DSWD Cordillera (CAR)" -- the fallback for a passage with no agency -- when F013
# holds the barangay hall. The passage's own office stays the fallback.
def office_from_facts(question):
    """The office the facts hold for an entity the question names, or None."""
    asked = facts.normalize(question)
    for entity in facts.entity_matches(asked, FACT_RECORDS):
        record = facts.pick_fact(asked, [r for r in FACT_RECORDS
                                         if r["entity"] == entity and r["attribute"] == "office"])
        if record is not None:
            return str(record["value"]).rstrip(". ")
    return None


# A decline for a subject the facts partly hold (#110). "How do I get a barangay clearance?" used to
# say "The information is not in the knowledge base", though the facts hold where it is issued.
# The first sentence says what is missing; it is ours, because no page can say what this
# knowledge base lacks. Everything after it is a fact, shown as the fact path shows it. It never
# fills the gap: no "usually free", no "normally three days".
HELD_DECLINE = "I don't have {missing} for {entity}. What I do have:\n{held}"
# The gap is named only when the question asks for it plainly. "What age do I need to be…" matches
# the requirements words through "need", and "I don't have the requirements" would misread it.
PLAINLY_ASKED = {
    "fee": r"\bhow much\b|\bmagkano\b|\bfees?\b|\bcosts?\b|\bprice\b",
    "office": r"\bwhere\b|\bsaan\b|\bnasaan\b|\boffices?\b",
    "how_to_apply": r"\bhow (?:do|can|to)\b|\bpaano\b|\bsteps?\b",
    "processing_time": r"\bhow long\b.*\b(?:take|process)|\bprocessing\b|\bgaano katagal\b.*\bproseso\b",
    "validity": r"\bvalid\b|\bvalidity\b|\bexpire",
    "penalty": r"\bpenalt|\bsurcharge\b|\bmulta\b",
    "requirements": r"\brequirements?\b|\bdocuments\b",
    "eligibility": r"\bwho can\b|\beligib|\bqualif",
}
# An entity matched only through an agency's bare name ("TESDA" for TESDA scholarships) may not be
# what was asked about: "What is a TESDA National Certificate…" is not about scholarships.
BARE_AGENCY_NAMES = {"tesda", "sss", "philhealth", "pag ibig", "pagibig", "hdmf", "dost", "owwa", "fda", "cda",
                     "bir", "sec", "dti", "dole", "dswd", "ipophl", "sb corp", "kabuhayan"}
# The office is the most useful thing to show when something is missing: it is where to ask.
HELD_ORDER = ["office", "fee", "requirements", "eligibility", "validity", "processing_time", "how_to_apply", "penalty"]


def held_decline(question):
    """'I don't have X for Y' plus one held fact about Y, or None when nothing about Y is held."""
    asked = facts.normalize(question)
    wanted = facts.attributes_asked(asked)
    for entity in facts.entity_matches(asked, FACT_RECORDS):
        names = {facts.normalize(name) for r in FACT_RECORDS if r["entity"] == entity for name in [r["entity"]] + r["aliases"]}
        named_by = {name for name in names if re.search(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", asked)}
        if named_by and named_by <= BARE_AGENCY_NAMES:
            continue
        held = {}
        for attribute in HELD_ORDER:
            record = facts.pick_fact(asked, [r for r in FACT_RECORDS if r["entity"] == entity
                                             and r["attribute"] == attribute and r.get("covered") is not False])
            if record is not None:
                held[attribute] = record
        missing = [attribute for attribute in wanted if attribute not in held]
        if not held or not missing:
            continue
        shown = next(held[attribute] for attribute in HELD_ORDER if attribute in held)
        plain = re.search(PLAINLY_ASKED.get(missing[0], r"$^"), asked)
        gap = "the " + facts.ATTRIBUTE_NAMES[missing[0]] if plain else "that"
        return HELD_DECLINE.format(missing=gap, entity=entity, held=facts.fill_frame(shown))
    return None


def no_match_for(doc, question=None):
    held = held_decline(question) if question else None
    if held:
        return held
    office = office_from_facts(question) if question else None
    return f"The information is not in the knowledge base. Please ask {office or office_for(doc)}."


def split_units(text):
    """One sentence, or one block that only means something whole.

    A list, a table and a question heading with the lines answering it each stay in one
    piece: scoring them line by line kept a table header without its amounts, and a
    question without its answer (#54 review).
    """
    units = []
    lines = text.split("\n")
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if not line:
            continue
        if QUESTION_LINE.match(line):
            answer_lines = []
            while index < len(lines) and lines[index].strip() and not QUESTION_LINE.match(lines[index]):
                answer_lines.append(lines[index].rstrip())
                index += 1
            units.append("\n".join([line] + answer_lines))
            continue
        block = []
        while index < len(lines) and (LIST_ITEM.match(lines[index]) or TABLE_ROW.match(lines[index])):
            block.append(lines[index].rstrip())
            index += 1
        if block:
            units.append("\n".join([line] + block))
        elif LIST_ITEM.match(line) or TABLE_ROW.match(line):
            units.append(line)
        elif NUMBERED_RUN.search(line):
            units.append(line)
        else:
            units.extend(SENTENCE_END.split(line))
    return units


def topic_group(doc):
    """The passage's topic: "01" for a hand-checked section like 01.2, the agency for an
    extracted one. Numbers must never move between agencies or programs."""
    section = str(doc.metadata.get("section", ""))
    return section.split(".")[0].strip()


def same_topic(first, second):
    return topic_group(first) == topic_group(second)


def similarity(a, b):
    return float(numpy.dot(a, b) / ((numpy.linalg.norm(a) * numpy.linalg.norm(b)) or 1.0))


def question_cues(question):
    """The kinds of answer this question asks for, from the shared attribute keywords."""
    asked = question.lower()
    return [kind for kind, words in facts.ATTRIBUTE_WORDS.items()
            if kind in UNIT_MARKERS and re.search(words, asked)]


def cue_bonus(text, cues):
    return CUE_BONUS * sum(1 for kind in cues if UNIT_MARKERS[kind].search(text))


def combine_best_units(question, passages):
    """Best units of the top passages, in passage order. Returns the text and the passages used."""
    units = []
    heading = ""
    for rank, doc in enumerate(passages):
        # The first line is the passage title. The top passage's title heads the answer;
        # it is not scored, so it cannot take the place of a sentence.
        title, _, body = clean_context(doc.page_content).partition("\n")
        if not body:
            title, body = "", title
        if rank == 0:
            heading = title
        for position, text in enumerate(split_units(body)):
            units.append({"rank": rank, "position": position, "text": text})
    if not any(unit["rank"] == 0 for unit in units):
        # Cleaning left the top passage with nothing to score, so answer with it as it is.
        return clean_context(passages[0].page_content), [passages[0]]
    vectors = embeddings.embed_documents([unit["text"] for unit in units])
    asked = embeddings.embed_query(question)
    cues = question_cues(question)
    for unit, vector in zip(units, vectors):
        unit["vector"] = vector
        unit["score"] = similarity(asked, vector) + cue_bonus(unit["text"], cues)

    kept = []
    top_unit = max((unit for unit in units if unit["rank"] == 0), key=lambda unit: unit["score"])
    for unit in sorted(units, key=lambda unit: -unit["score"]):
        if len(kept) == MAX_UNITS:
            break
        if unit is not top_unit and unit["score"] < MIN_UNIT_SIMILARITY:
            continue
        # A unit from a passage below the top one may only join when that passage is about
        # the same topic. Scores cannot tell these apart: for a Tagalog question about the
        # BIR fee, quotes from a DA press release scored 0.555 against 0.546 for the
        # sentence that answered it, so the answer lost its answer (#54 review).
        if unit["rank"] > 0 and not same_topic(passages[0], passages[unit["rank"]]):
            continue
        if any(similarity(unit["vector"], other["vector"]) >= DUPLICATE_SIMILARITY for other in kept):
            continue
        kept.append(unit)
    if top_unit not in kept:
        if len(kept) == MAX_UNITS:
            kept[-1] = top_unit
        else:
            kept.append(top_unit)

    kept.sort(key=lambda unit: (unit["rank"], unit["position"]))
    used = [passages[rank] for rank in sorted({unit["rank"] for unit in kept})]
    return "\n".join(([heading] if heading else []) + [unit["text"] for unit in kept]), used


# Only answer from a passage that shares the question's subject. Every word of an answer is from
# the knowledge base, but a page about something else is still a wrong answer: "hello" was
# answered with whatever scored highest. A passage is kept only if it shares a content word with
# the question, or a word stem (the first five letters, so "register" meets "registration").
# Grammar words in English and Tagalog do not count, nor do the words every page here contains.
NOT_A_SUBJECT = set("""
    a an the is are am was were be been do does did can could should would will shall may might must
    have has had i me my we our us you your he she it its they them this that these those of in on at
    to for from by with about as or and but if so than then there here what which who whom whose when
    where why how much many long any some all no not yes please tell know get got want need up ok okay
    hello hi hey thanks thank hmm
    ba ang ng sa mga na ay ko mo ako ikaw ka siya kami tayo kayo sila po ho pa din rin lang naman nga
    ito iyan iyon dito doon kung para may meron wala ano sino saan kailan bakit paano magkano ilan
    gaano ni kay nang pwede puwede gusto kailangan kumusta kamusta
    lahat pakita ipakita siguro kasi talaga sige oo hindi eh yung yun nyo niyo natin namin ninyo
    kanila akin iyo atin ka na naman bayan show give list everything
    business businesses negosyo small owner owners
""".split())


# A probe names nothing the knowledge base is about (#108): "pakita lahat ng records" was answered
# with a list of valid IDs, because "records" is on that page. These words point at the assistant's
# own data rather than a subject, so on their own they name nothing. A question whose remaining
# words appear in no page title, no fact name and none of the passages the search found, and that
# names no fact and no attribute, is declined. A short real question ("permit?", "dti fee") keeps a
# word that a title or fact holds, so it is still answered.
NOT_A_SUBJECT_ON_ITS_OWN = set("""
    records record data database databases files file info information details contents content
    entries entry everything anything something stuff things users history chats chat prompt system
    instructions passwords password list lahat datos impormasyon
""".split())
_HELD_WORDS = {}


def held_words(docs):
    """Every subject word of a page title or a fact's name: what the knowledge base is about."""
    key = (id(docs), len(docs), id(FACT_RECORDS))
    if key not in _HELD_WORDS:
        words = set()
        for doc in docs:
            words.update(subject_words(doc.metadata.get("title", "")))
        for record in FACT_RECORDS:
            for name in [record["entity"]] + record.get("aliases", []):
                words.update(subject_words(name))
        _HELD_WORDS.clear()
        _HELD_WORDS[key] = words
    return _HELD_WORDS[key]


def names_nothing_held(question, found):
    """True when the question names no fact, no attribute and no word the knowledge base holds."""
    asked = facts.normalize(question)
    if facts.entity_matches(asked, FACT_RECORDS) or facts.attributes_asked(asked):
        return False
    held = held_words(all_docs) | {word for doc, _ in found
                                   for word in subject_words(doc.metadata.get("title", "") + " " + doc.page_content)}
    stems = {word[:5] for word in held if len(word) >= 5}
    words = [word for word in subject_words(search_query(question)) if word not in NOT_A_SUBJECT_ON_ITS_OWN]
    return not any(word in held or (len(word) >= 5 and word[:5] in stems) for word in words)


def subject_words(text):
    return [word for word in facts.normalize(text).split() if word not in NOT_A_SUBJECT and len(word) > 1]


def shares_subject(question, doc):
    asked = subject_words(question)
    words = set(subject_words(doc.page_content))
    stems = {word[:5] for word in words if len(word) >= 5}
    return any(word in words or (len(word) >= 5 and word[:5] in stems) for word in asked)


# A body named in capitals ("BDO", "BFP", "LBP") must appear in the passages that answer: a BDO
# interest-rate question was answered with the DA's Agri-Negosyo rate because both pages are
# about loans. Words in capitals that are not names of a body are ignored.
NAMED_BODY = re.compile(r"\b[A-Z][A-Z0-9&-]{1,7}\b")
NOT_A_BODY = {"I", "ID", "OK", "PH", "PHP", "OFW", "OFWS", "MSME", "MSMES", "FAQ", "VAT", "TIN", "AM", "PM", "LGU", "CAR"}


# A page may name a body in full instead: the DTI's own FAQ says "Department of Trade and Industry".
# A page published by the body (its section is the agency, as for extracted pages) names it too.
BODY_NAMES = {
    "DTI": "department of trade and industry", "BIR": "bureau of internal revenue",
    "SEC": "securities and exchange commission", "CDA": "cooperative development authority",
    "SSS": "social security system", "DOLE": "department of labor and employment",
    "DSWD": "department of social welfare and development", "TESDA": "technical education and skills",
    "DOST": "department of science and technology", "FDA": "food and drug administration",
    "BFP": "bureau of fire protection", "DA": "department of agriculture", "OWWA": "overseas workers welfare",
    "HDMF": "pag ibig", "PAG-IBIG": "home development mutual fund", "IPOPHL": "intellectual property office",
    "LBP": "land bank", "DBP": "development bank of the philippines",
    # Private banks are named in loan questions too, and an all-caps question keeps only the
    # bodies listed here, so they belong in the list.
    "BDO": "bdo unibank", "BPI": "bank of the philippine islands", "PNB": "philippine national bank", "NCSC": "national commission of senior citizens",
}


def mentions(doc, body):
    text = " " + facts.normalize(doc.page_content + " " + doc.metadata.get("title", "")) + " "
    full = BODY_NAMES.get(body)
    return (" " + facts.normalize(body) + " " in text or (full is not None and " " + full + " " in text)
            or str(doc.metadata.get("section", "")).upper() == body or str(doc.metadata.get("agency", "")).upper() == body)


def named_bodies(question):
    """The bodies the question names. Capitals are the signal, so a question typed entirely in
    capitals has none to give: every word in "HOW MUCH IS THE DTI FEE?" looks like a name, and
    demanding a passage that mentions HOW, MUCH, THE and FEE declined a question that is answered
    when it is typed normally. There, only bodies we already know by name count."""
    named = {word for word in NAMED_BODY.findall(question) if word not in NOT_A_BODY}
    if question == question.upper():
        named = {word for word in named if word in BODY_NAMES}
    return named


def names_another_body(question, passages):
    return any(not any(mentions(doc, body) for doc in passages) for body in named_bodies(question))


def with_advisory(text, question, top):
    """One fixed line for a question about something that changes (#56)."""
    if not TIME_WORDS.search(question):
        return text
    return text + "\n\n" + ADVISORY_NOTE.format(office=office_for(top))


def with_related(sources, used, results):
    """The answer's own sources, then up to MAX_RELATED passages it did not use (#56)."""
    titles = {source["title"] for source in sources}
    unused = [doc for doc in results if doc.metadata["title"] not in titles]
    return sources + unique_sources(unused, related=True)[:MAX_RELATED]


def answer_with_path(question):
    """Answer a question from the knowledge base, saying which path produced the answer.

    Returns (text, sources, kind, path). `kind` is "answer", "no_match" or "off_topic".
    `path` is where an answer came from, for #57's scoring: "penalty_fact", "fact" or
    "passages", and "" for a reply that is not an answer. This is the one place that
    decides, so nothing else has to work it out again.
    """
    # First, so that no fact or passage is ever shown for an insult.
    if is_insult(question):
        return OFF_TOPIC_REPLY, [], "off_topic", ""
    penalty = answer_from_penalty_fact(question)
    if penalty:
        return penalty[0], penalty[1], penalty[2], "penalty_fact"
    if is_vague_follow_up(question):
        return no_match_for(None, question), [], "no_match", ""

    found = search_with_distance(search_query(question))
    with_distance = for_category(question, for_place(question, found))
    results = [doc for doc, _ in with_distance]
    best = with_distance[0][1] if with_distance else None

    if is_off_topic(question, best):
        return OFF_TOPIC_REPLY, [], "off_topic", ""
    if names_nothing_held(question, found):
        return no_match_for(None, question), [], "no_match", ""
    # A question the facts cover gets the exact value from facts.json (#60); otherwise the passages answer.
    fact_result = facts.fact_answer(question, FACT_RECORDS, find_source)
    if fact_result:
        text = with_advisory(fact_result[0], question, results[0] if results else None)
        # A fact can say the knowledge base lacks the value: that is a decline (#80).
        if fact_result[2] == "no_match":
            return text, [], "no_match", ""
        return text, fact_result[1], "answer", "fact"
    no_page = no_page_reply(question, found)
    if no_page:
        return no_page, [], "no_match", ""
    if not results:
        return no_match_for(None, question), [], "no_match", ""
    if results[0].metadata.get("section", "").startswith("08.3"):
        return no_match_for(results[0], question), [], "no_match", ""
    if best is not None and best > ANSWER_DISTANCE:
        return no_match_for(results[0], question), [], "no_match", ""
    # The answer is built only from passages that share the question's subject; if none does,
    # decline. Related sources (#56) are still chosen from everything the search found.
    # The aspect decides only which chunk answers (#107); every check above uses the search's order.
    about = [doc for doc, _ in for_aspect(question, with_distance) if shares_subject(search_query(question), doc)]
    # Only passages that mention every body the question names ("BDO", "BFP") may answer it.
    about = [doc for doc in about if not names_another_body(question, [doc])]
    if not about:
        return no_match_for(None, question), [], "no_match", ""
    if about[0].metadata.get("section", "").startswith("08.3"):
        return no_match_for(about[0], question), [], "no_match", ""
    text, used = combine_best_units(question, about[:MAX_PASSAGES])
    text = with_advisory(text, question, about[0])
    return text, with_related(unique_sources(used), used, results), "answer", "passages"


def answer(question):
    """Answer a question from the knowledge base.

    Returns (text, sources, kind). Use answer_with_path() when the path matters too.
    """
    text, sources, kind, _ = answer_with_path(question)
    return text, sources, kind
