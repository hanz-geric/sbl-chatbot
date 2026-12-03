"""No LLM and no outside source: every reply comes from our own data.

Since #48 the app is extractive. Every reply is a value from data/facts.json, sentences copied
from an indexed chunk, or a fixed decline line. These tests fail if a text-generation model or a
web-search client is ever added back, so it cannot happen by accident.
"""
import re
from pathlib import Path

HERE = Path(__file__).parent
# Clients of text-generation models and web search the project has used or might reach for.
FORBIDDEN = re.compile(
    r"\bollama\b|\bChatOllama\b|\bopenai\b|\banthropic\b|\btavily\b|\bgroq\b|\bcohere\b|\bmistralai\b"
    r"|\bgoogle\.generativeai\b|\bllama_cpp\b|\bgpt4all\b|\bvllm\b|\bpipeline\(\s*[\"']text-generation"
    r"|\bAutoModelFor(?:CausalLM|Seq2SeqLM)\b|\bgenerate\(|\brequests\.(?:get|post)\(|\burllib\.request\b",
    re.IGNORECASE)
# The scrapers fetch pages when the knowledge base is built, never while the app answers.
BUILD_TIME_ONLY = {"crawl.py", "scrape.py"}
APP_FILES = [path for path in HERE.glob("*.py")
             if not path.name.startswith("test_") and path.name not in BUILD_TIME_ONLY]


def offending_lines(paths):
    found = []
    for path in paths:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            if FORBIDDEN.search(code):
                found.append(f"{path.name}:{number}: {line.strip()}")
    return found


def test_no_app_file_uses_a_text_generation_model_or_web_search():
    assert APP_FILES, "no app files found"
    assert offending_lines(APP_FILES) == []


def test_requirements_list_no_llm_or_web_search_client():
    packages = [line.split("==")[0].strip().lower()
                for line in (HERE / "requirements.txt").read_text(encoding="utf-8").splitlines() if line.strip()]

    assert [p for p in packages if FORBIDDEN.search(p) or p in {"langchain-ollama", "langchain-openai", "langchain-community"}] == []


def test_the_check_would_catch_an_llm(tmp_path):
    sneaky = tmp_path / "sneaky.py"
    sneaky.write_text("import ollama\nfrom langchain_ollama import ChatOllama\n", encoding="utf-8")

    assert len(offending_lines([sneaky])) == 2


def test_templates_do_not_describe_a_model_writing_answers():
    text = "\n".join(path.read_text(encoding="utf-8").lower() for path in (HERE / "templates").glob("*.html"))

    assert not re.search(r"\bgemma\b|\bllama\b|\bollama\b|writing an answer", text)
