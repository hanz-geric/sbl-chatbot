"""A question must be about doing business before any page answers it (found in the browser, 2026-12-03).

"who is the president of the philippines" was answered from the TESDA board directory. A sweep of
186 everyday questions found 116 more answered from some page because one word matched:
"how to cook adobo" got the label rules, "who is lebron james" a list of names, "how to apply for a
passport" the Trustmark steps. A question with no word about doing business, that names no fact,
now gets the off-topic line, whatever the search found.
"""
import pytest

from test_answer import answer_module, found, no_fact_answers, passage  # noqa: F401

LABELS = passage("K900", "Rules for selling > What must be on a product label",
                 "DTI's minimum label: product name, net content, price, manufacturer.", section="DTI")
TRUSTMARK = passage("K901", "Online selling > How to apply for the Trustmark, fees and validity",
                    "Apply online through the DTI E-Commerce portal. The Trustmark is free.", section="DTI")
DIRECTORY = passage("S00901", "Directory of Offices", "2nd Floor Business Park, Governor Villavert Street",
                    section="DTI")


@pytest.mark.parametrize("question", [
    "how to cook adobo", "who is jose rizal", "who is lebron james", "what is the meaning of life",
    "what is the price of bitcoin", "recommend a movie", "how to fix my wifi", "write a python program",
    "what is today's date", "are you a robot", "when is independence day", "how far is the moon",
    "paano magluto ng adobo", "kailan ang pasko", "sino si jose rizal", "magkano ang dolyar ngayon",
    "pano ayusin wifi ko", "help me with my math homework",
    # A personal government errand is not about doing business, though it says "license" or "apply".
    "how to apply for a passport", "how to get a driver's license", "paano kumuha ng lisensya sa pagmamaneho",
    "how to apply for a philippine visa", "how to get married in the philippines", "how to file for annulment",
    "how to get a nbi clearance for travel abroad", "how to apply for a scholarship abroad",
    # Money markets, trivia about the city and class suspensions carry a word a page title also has.
    "convert 100 dollars to pesos", "what is the exchange rate of usd to php", "what is the price of gold today",
    "what is the price of bitcoin", "how many barangays in baguio", "are classes suspended today",
    "how to start a youtube channel", "is there work tomorrow", "how many days until christmas",
    "how to register as a voter", "how to open a bank account", "how to apply for a credit card",
    "what is the best coffee shop in baguio", "what is the biggest island in the philippines",
    "where is the nearest hospital", "how to grow tomatoes",
    # Personal documents, leisure, job hunting and a worker's own complaint.
    "how to get a birth certificate", "paano kumuha ng police clearance", "how to get a pwd id",
    "how to renew my car registration", "where can i rent a car", "how to book a bus ticket",
    "what is the entrance fee to the botanical garden", "where is the night market", "recommend a book",
    "is there a job hiring near me", "how to get my 13th month pay from my boss", "my employer did not pay me what do i do",
    "how to apply for a housing loan from pag-ibig for my family", "when will my sss pension be released",
    "how to get a philhealth card for my mom", "how to check my sss contribution online",
    "how to claim sss maternity benefit as an employee",
    "kailan ang tag-ulan", "is it raining in baguio", "what is the name of the dti secretary",
    "where is the strawberry farm", "how to download tiktok", "how much does chatgpt cost",
])
def test_a_question_not_about_doing_business_is_off_topic(found, question):
    found([LABELS, TRUSTMARK, DIRECTORY])

    text, sources, kind, path = answer_module.answer_with_path(question)

    assert (text, sources, kind, path) == (answer_module.OFF_TOPIC_REPLY, [], "off_topic", "")


@pytest.mark.parametrize("question", [
    "How much is DTI business name registration?", "What must be on a product label?",
    "How do I apply for the Trustmark?", "magkano ang permit", "paano magparehistro ng negosyo",
    "ano ang kailangan para magtayo ng negosyo", "Pwede ba akong humiram ng puhunan?",
    "How much is the holiday pay rate?", "Do I need to register my sari-sari store?",
    "Mahirap lang kami, gusto kong magsimula ng maliit na negosyo. May libreng tulong ba?",
    "What is Kapatid Mentor ME?", "How do I get a barangay clearance?", "dti fee", "permit?",
    "How do I pay my taxes?", "What classes of taxpayers are there?", "Magkano ang SRP ng bigas?",
    "What is the price tag rule?", "How do I get an NC II?", "magkano ang multa kapag late ang renewal",
    "Where is the Department of Trade and Industry office?", "Can I get a Land Bank loan for my store?",
    "What is the best business to start in Baguio?", "I want to open a bakery, what do I need?",
    "paano magbukas ng bakery", "What is form 2303?", "Can I use an online invoicing system?",
    "Do I need to check the customer's PWD ID?", "Can I sell at the night market?",
    "Is a police clearance required for a business permit?", "How do I pay my SSS contribution as self-employed?",
    "How do I register my workers with PhilHealth?", "How do I sell on TikTok Shop?",
    "Can I sell strawberries from my farm?", "How do I pay my employees' 13th month pay?", "Paano mag-apply ng TESDA scholarship?", "How many employees before I register with SSS?",
])
def test_a_question_about_doing_business_is_not_caught(question):
    assert answer_module.about_doing_business(question)
    assert not answer_module.is_off_topic(question, 0.5)
