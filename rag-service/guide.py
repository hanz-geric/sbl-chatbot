"""The guided "Start a business" checklist (#62).

The steps come from this one table so the team can check them against the knowledge base,
and every value shown comes from `facts.json`. Nothing here is an answer written ahead of
time: a step with no facts says so.

What this module contributes is structure, not content: which steps there are, the order
they are done in, and the headings that label them. The text of an answer is always the
retrieved value. The one sentence written here is the decline for a step the knowledge
base does not cover, and it names no office, fee or requirement.
"""

import facts

# What each choice adds, in the order the steps are done.
REGISTRY = {
    "sole": "DTI business name registration",
    "corporation": "SEC stock corporation",
    "cooperative": "CDA cooperative registration",
}
PERMIT = {
    "Baguio City": "Mayor's Permit",
    "La Trinidad": "La Trinidad business permit",
}
# A town with no facts of its own still gets the step, so the checklist is not silent
# about a permit it needs. It names the permit and nothing else: saying where to go
# would be our claim, and the knowledge base has no office for this town.
OTHER_PERMIT = {"name": "Business permit"}
COMMON = ["barangay clearance", None, "BIR registration"]   # None is the permit for the location
FOOD = "FDA License to Operate"
EMPLOYER = ["SSS employer registration", "PhilHealth employer registration", "Pag-IBIG employer registration"]
# Shown for each step, in this order, when the entity has them.
STEP_ATTRIBUTES = ["fee", "office", "requirements"]
NO_FACTS = "Details for this step are not in the knowledge base."


def step_for(entity, location, records, find_source):
    """One step: its name and the lines its facts give, with the sources behind them."""
    lines = []
    sources = []
    for attribute in STEP_ATTRIBUTES:
        candidates = [r for r in records if r["entity"] == entity and r["attribute"] == attribute]
        record = facts.pick_for_place(location, candidates)
        if record is None:
            continue
        lines.append(facts.fill_frame(record))
        if record.get("covered") is False:
            # The line says the knowledge base lacks the value, so there is nothing to cite (#80).
            continue
        source = find_source(record["source_id"])
        if source is not None and source["title"] not in [s["title"] for s in sources]:
            sources.append({**source, "checked": record["checked"]})
    return {"name": entity, "lines": lines, "sources": sources}


def checklist(business_type, sells_food, location, records=None, find_source=None):
    """The steps for these choices, each with the facts that cover it."""
    records = facts.load_facts() if records is None else records
    entities = [REGISTRY[business_type]]
    for entity in COMMON:
        entities.append(PERMIT.get(location) if entity is None else entity)
    if sells_food:
        entities.append(FOOD)

    steps = []
    for entity in entities:
        if entity is None:
            steps.append({"name": OTHER_PERMIT["name"], "lines": [NO_FACTS],
                          "sources": []})
            continue
        steps.append(step_for(entity, location, records, find_source))
    return steps


LOCATIONS = ["Baguio City", "La Trinidad", "Benguet"]
PLACE_NAMES = {"Baguio City": "Baguio City", "La Trinidad": "La Trinidad", "Benguet": "your Benguet town"}
HEADING = "Steps to start a business in {place}:"


def as_text(steps, location):
    """The checklist as one plain-text answer, numbered in the order the steps are done."""
    lines = [HEADING.format(place=PLACE_NAMES.get(location, location))]
    for number, step in enumerate(steps, start=1):
        lines.append("")
        name = step["name"]
        lines.append(f"{number}. {name[:1].upper() + name[1:]}")
        if step["lines"]:
            lines.extend(step["lines"])
        else:
            lines.append(NO_FACTS)
    return "\n".join(lines)


def all_sources(steps):
    """Every source behind the checklist, each listed once."""
    sources = []
    for step in steps:
        for source in step["sources"]:
            if source["title"] not in [known["title"] for known in sources]:
                sources.append(source)
    return sources
