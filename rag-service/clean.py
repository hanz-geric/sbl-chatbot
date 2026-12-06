import re

# Passages carry notes meant for the team: status labels, cross-references to other sections
# and leftover layout. The index stores passages already cleaned (#50), and answers show them
# as written, so this is the one place that strips those notes.


def clean_context(text):
    text = str(text or "")
    text = re.sub(r"\n?\(Status:[^)]*\)", "", text, flags=re.I)
    text = re.sub(r"\n?Source: sections [^\n]*of this knowledge base[^\n]*", "", text)
    # The passage's own source line is shown by the answer card instead (#61).
    text = re.sub(r"(?m)^\s*Source: https?://[^\n]*$", "", text)
    # The title's own section number, on the first line only.
    text = re.sub(r"^\d\d(?:\.\d+[A-Z]?)?\s+", "", text)
    # On later lines a bare two-digit number is content ("60 : 40", "31 December"),
    # so a section number there must carry a dot segment.
    text = re.sub(r"(?m)^\s*\d\d(?:\.\d+[A-Z]?)+\s+", "", text)
    text = re.sub(r"\*?\((?:VERIFIED|FOR VALIDATION|INTERVIEW-DERIVED|UNVERIFIED|PENDING|GENERAL GUIDANCE)[^)]*\)\*?", "", text)
    # The same labels also appear without brackets, and inside a longer note to the team.
    text = re.sub(r"\s*\((?:[^()]*?)(?:VERIFIED|FOR VALIDATION|INTERVIEW-DERIVED|UNVERIFIED|PENDING|GENERAL GUIDANCE)[^()]*\)", "", text)
    text = re.sub(r"\s*Status:\s*(?:VERIFIED|FOR VALIDATION|INTERVIEW-DERIVED|UNVERIFIED|PENDING|GENERAL GUIDANCE)[^.\n]*\.?", "", text)
    text = re.sub(r"\(\s*see [^)]*\)", "", text, flags=re.I)
    text = re.sub(r"\s*see \d\d(?:\.\d+[A-Z]?)*(?:(?:,\s*|,?\s*and\s+)\d\d(?:\.\d+[A-Z]?)*)*\.?", "", text, flags=re.I)
    text = re.sub(r"\(\s*\d\d\.\d[^)]*\)", "", text)
    # A cross-reference was the whole answer; drop the line rather than leave "question →"
    text = re.sub(r"^.*?(?:->|\u2192)[ \t]*$\n?", "", text, flags=re.M)
    # Layout left by the extractor: rules and quote markers on their own line.
    text = re.sub(r"(?m)^\s*(?:[-=]{3,}|>{1,})\s*$", "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"[ \t]+([;,.])", r"\1", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # A table's last row keeps its closing bar: without it the row is shown below the table as
    # plain text with bars (found in the browser on "Where to go for help", 2026-12-03).
    text = text.rstrip()
    if text.rsplit("\n", 1)[-1].lstrip().startswith("|"):
        return text if text.endswith("|") else text + " |"
    # Leftover punctuation at the end, but never a list marker that starts the passage.
    return re.sub(r"[\s\-:;|]+$", "", text).strip()
