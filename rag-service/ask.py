
import sys
import time

from answer import answer


def ask(question):
    start = time.time()
    text, sources, kind = answer(question)
    total = time.time() - start

    print(f"\nAnswer: {text}")

    if kind == "answer" and sources:
        print("\nSources:")
        for source in sources:
            line = f"  - {source['title']}"
            if source["status"]:
                line += f"  [{source['status']}]"
            if source["url"]:
                line += f"  {source['url']}"
            print(line)

    print(f"\n(answer in {total:.2f} s)")


if len(sys.argv) > 1:
    ask(" ".join(sys.argv[1:]))
else:
    print("Small Business and Livelihood Assistant. Type a question, or press Enter to quit.")

    while True:
        question = input("\nYou: ").strip()

        if not question:
            break

        ask(question)
