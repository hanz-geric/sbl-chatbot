"""The assistant's own voice around an answer.

An answer from the knowledge base is shown under one opening line that fits the question, such as
"Here's how to apply — Sari-sari store in Baguio City:". The opening line is a fixed sentence
written here, in English or Tagalog to match the question. Everything under it is the answer
exactly as answer.py gives it: no model rewords anything, so nothing can be made up. The source
and the checked date are already on the answer card, and the page footer already asks the reader
to confirm with the office, so neither is repeated. A decline is a fixed line already and is left
as it is.
"""
import re

import facts

# A question is answered in Tagalog when it asks with a Tagalog question word, or uses two or more
# Tagalog function words ("ng", "sa", "ang", "ba", "po" ...). Taglish counts as Tagalog.
TAGALOG_QUESTION = re.compile(r"\b(?:paano|magkano|saan|sino|kailan|bakit|ilan|gaano|ano)\b")
TAGALOG_WORDS = re.compile(r"\b(?:ang|ng|mga|sa|ba|po|ko|ako|namin|natin|pwede|puwede|kailangan|"
                           r"para|may|meron|wala|nasaan|pano|pa|na|lang|din|rin)\b")
# Tagalog words that say what is asked, for the opening line.
TAGALOG_ASKS = [("fee", r"\bmagkano\b|\bbayad\b|\bhalaga\b"),
                ("office", r"\bsaan\b|\bnasaan\b|\bopisina\b|\btanggapan\b"),
                ("eligibility", r"\bsino\b"),
                ("processing_time", r"\bgaano katagal\b|\bilang araw\b"),
                ("requirements", r"\bkailangan\b|\brequirements?\b"),
                ("penalty", r"\bmulta\b|\bpenalty\b"),
                ("how_to_apply", r"\bpaano\b|\bpano\b")]

OPENINGS = {
    "en": {"fee": "Here's the fee", "requirements": "Here's what you need", "office": "Here's where to go",
           "eligibility": "Here's who can apply", "validity": "Here's how long it stays valid",
           "processing_time": "Here's how long it takes", "penalty": "Here's the penalty",
           "how_to_apply": "Here's how to apply", None: "Here's what I found"},
    "tl": {"fee": "Narito ang bayad", "requirements": "Narito ang mga kailangan", "office": "Narito kung saan pupunta",
           "eligibility": "Narito kung sino ang puwedeng mag-apply", "validity": "Narito kung gaano katagal ito valid",
           "processing_time": "Narito kung gaano katagal ang proseso", "penalty": "Narito ang multa",
           "how_to_apply": "Narito kung paano mag-apply", None: "Narito ang nakita ko"},
}
# "How do I open a store" asks how, like "how do I apply".
HOW = re.compile(r"\bhow (?:do|can|should|to)\b")
SECTION_NUMBER = re.compile(r"^\d\d(?:\.\d*[A-Z]?)?\s+")
# A one-fact answer starts with the fact's own label, "Fee — DTI business name registration:".
FACT_LABEL = re.compile(r"^[A-Z][a-z ]+ — (.+):$")


def is_tagalog(question):
    asked = facts.normalize(question)
    return bool(TAGALOG_QUESTION.search(asked)) or len(set(TAGALOG_WORDS.findall(asked))) >= 2


def what_is_asked(question, tagalog):
    asked = facts.normalize(question)
    if tagalog:
        for attribute, words in TAGALOG_ASKS:
            if re.search(words, asked):
                return attribute
    found = facts.attributes_asked(asked)
    # "How do I start ... and what do I need" is a how-to question first.
    if HOW.search(asked) and "how_to_apply" in found:
        return "how_to_apply"
    return found[0] if found else ("how_to_apply" if HOW.search(asked) else None)


def subject_of(title):
    """The page a title is about: the last part of "Topic > Page", without the section number."""
    return SECTION_NUMBER.sub("", title).split(">")[-1].strip()


def speak(question, text, sources, kind, path):
    """The answer under an opening line in the assistant's voice. A decline is returned as it is."""
    if kind != "answer":
        return text
    language = "tl" if is_tagalog(question) else "en"
    opening = OPENINGS[language][what_is_asked(question, language == "tl")]
    own = [source for source in sources if not source.get("related")]
    first, _, rest = text.partition("\n")
    if path == "passages" and own:
        subject = subject_of(own[0]["title"])
        # The passage path starts the answer with the page title; the opening line takes its place.
        body = rest if rest and subject_of(first) == subject else text
        return f"**{opening} — {subject}:**\n{body}"
    label = FACT_LABEL.match(first)
    if path == "fact" and label and rest and not any(FACT_LABEL.match(line) for line in rest.split("\n")):
        # One fact: its label becomes the opening line. Several facts keep their own labels.
        return f"**{opening} — {label.group(1)}:**\n{rest}"
    if path == "penalty_fact":
        return f"**{OPENINGS[language]['penalty']}:**\n{text}"
    return text
