import re

OFF_TOPIC_REPLY = "I can only help with small business and livelihood questions for Baguio City and Benguet."
NO_RESULTS_REPLY = "I can help with small business and livelihood questions for Baguio City and Benguet, such as registering a business, permits, loans and training. What would you like to know?"


def clean_context(text):
    text = re.sub(r"\n?\(Status:[^)]*\)", "", text)
    text = re.sub(r"\n?Source: sections [^\n]*of this knowledge base[^\n]*", "", text)
    text = re.sub(r"^\d\d(?:\.\d+[A-Z]?)?\s+", "", text)
    text = re.sub(r"\*?\((?:VERIFIED|FOR VALIDATION|INTERVIEW-DERIVED|UNVERIFIED|PENDING|GENERAL GUIDANCE)[^)]*\)\*?", "", text)
    text = re.sub(r"\(\s*see [^)]*\)", "", text, flags=re.I)
    text = re.sub(r"\s*see \d\d(?:\.\d+[A-Z]?)*(?:(?:,\s*|,?\s*and\s+)\d\d(?:\.\d+[A-Z]?)*)*\.?", "", text, flags=re.I)
    text = re.sub(r"\(\s*\d\d\.\d[^)]*\)", "", text)
    # A cross-reference was the whole answer; drop the line rather than leave "question →"
    text = re.sub(r"^.*?(?:->|\u2192)[ \t]*$\n?", "", text, flags=re.M)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"[ \t]+([;,.])", r"\1", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
