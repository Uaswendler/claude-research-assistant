import anthropic
from tavily import TavilyClient
from dotenv import load_dotenv
import os
from datetime import datetime

load_dotenv()

anthropic_client = anthropic.Anthropic()
tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

LOG_FILE = "research_log.txt"
conversation_history = []

def save_to_log(question, answer):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"\n{'='*60}\n")
        f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Question: {question}\n")
        f.write(f"Answer:\n{answer}\n")

print("Ask Claude anything! (type 'quit' to exit, 'clear' to reset memory)\n")

while True:
    query = input("Your question: ").strip()

    if query.lower() == "quit":
        print("Goodbye!")
        break

    if query.lower() == "clear":
        conversation_history = []
        print("Memory cleared!\n")
        continue

    if not query:
        continue

    print("\nSearching the web...")
    search_results = tavily_client.search(query=query, max_results=3)

    context = "\n\n".join([
        f"Source: {r['url']}\n{r['content']}"
        for r in search_results['results']
    ])

    # Add user message to history
    conversation_history.append({
        "role": "user",
        "content": f"Based on these search results, answer the question: {query}\n\nSearch results:\n{context}"
    })

    print("Thinking...\n")
    message = anthropic_client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1024,
        messages=conversation_history
    )

    answer = message.content[0].text

    # Add Claude's response to history
    conversation_history.append({
        "role": "assistant",
        "content": answer
    })

    print(f"Claude: {answer}\n")
    print("-" * 60 + "\n")

    save_to_log(query, answer)
    print(f"(Response saved to {LOG_FILE})\n")