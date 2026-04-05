from flask import Flask, request, jsonify, render_template_string
import anthropic
from tavily import TavilyClient
from dotenv import load_dotenv
import os
import sqlite3
from datetime import datetime

load_dotenv()

app = Flask(__name__)
anthropic_client = anthropic.Anthropic()
tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

SYSTEM_PROMPT = """You are a helpful, knowledgeable research assistant.
You answer questions clearly and concisely based on web search results.
After your answer, always suggest exactly 2-3 follow-up questions the user might want to ask.
Format the follow-up questions at the very end like this:
FOLLOWUPS:
- [question 1]
- [question 2]
- [question 3]"""

conversation_history = []

HTML = """
<!DOCTYPE html>
<html data-theme="light">
<head>
    <title>Ask Claude</title>
    <style>
        :root[data-theme="light"] {
            --bg: #f5f5f5; --surface: #ffffff; --text: #333;
            --subtext: #666; --border: #ddd;
            --user-bubble: #007bff; --user-text: #fff;
            --answer-bubble: #e9e9e9; --answer-text: #333;
            --btn: #007bff; --btn-hover: #0056b3;
            --secondary: #888; --secondary-hover: #555;
            --source-bg: #f0f7ff; --source-border: #007bff;
            --tab-active-bg: #007bff; --tab-active-text: white;
            --tab-inactive-bg: #ddd; --tab-inactive-text: #555;
        }
        :root[data-theme="dark"] {
            --bg: #1a1a2e; --surface: #16213e; --text: #e0e0e0;
            --subtext: #aaa; --border: #333366;
            --user-bubble: #0066cc; --user-text: #fff;
            --answer-bubble: #0f3460; --answer-text: #e0e0e0;
            --btn: #0066cc; --btn-hover: #0044aa;
            --secondary: #444; --secondary-hover: #222;
            --source-bg: #0a2040; --source-border: #0066cc;
            --tab-active-bg: #0066cc; --tab-active-text: white;
            --tab-inactive-bg: #0f1a30; --tab-inactive-text: #aaa;
        }
        * { box-sizing: border-box; transition: background 0.3s, color 0.3s; }
        body { font-family: Arial, sans-serif; max-width: 860px; margin: 40px auto; padding: 0 20px; background: var(--bg); color: var(--text); }
        .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        h1 { margin: 0; color: var(--text); }
        .dark-toggle { background: none; border: 2px solid var(--border); color: var(--text); padding: 6px 14px; border-radius: 20px; cursor: pointer; font-size: 0.9em; }
        .tabs { display: flex; gap: 4px; margin-bottom: 0; }
        .tab { padding: 9px 22px; border-radius: 8px 8px 0 0; cursor: pointer; border: none; font-size: 1em; font-weight: bold; }
        .tab.active { background: var(--tab-active-bg); color: var(--tab-active-text); }
        .tab.inactive { background: var(--tab-inactive-bg); color: var(--tab-inactive-text); }
        .panel { display: none; }
        .panel.active { display: block; }
        #chat-box { background: var(--surface); border-radius: 0 8px 8px 8px; padding: 20px; height: 430px; overflow-y: auto; margin-bottom: 15px; border: 1px solid var(--border); }
        .question { background: var(--user-bubble); color: var(--user-text); padding: 10px 15px; border-radius: 8px; margin: 8px 0; text-align: right; }
        .answer { background: var(--answer-bubble); color: var(--answer-text); padding: 10px 15px; border-radius: 8px; margin: 8px 0; white-space: pre-wrap; line-height: 1.5; }
        .sources { background: var(--source-bg); border-left: 3px solid var(--source-border); padding: 8px 12px; border-radius: 4px; margin: 4px 0 6px; font-size: 0.85em; }
        .sources a { color: var(--btn); display: block; margin: 3px 0; word-break: break-all; text-decoration: none; }
        .sources a:hover { text-decoration: underline; }
        .followups { margin: 6px 0 10px; }
        .followup-label { font-size: 0.85em; color: var(--subtext); margin-bottom: 4px; }
        .followup-btn { background: none; border: 1px solid var(--border); color: var(--text); padding: 5px 12px; border-radius: 14px; cursor: pointer; margin: 3px; font-size: 0.85em; }
        .followup-btn:hover { background: var(--btn); color: white; border-color: var(--btn); }
        .status { color: var(--subtext); font-style: italic; font-size: 0.9em; padding: 6px 0; }
        #input-area { display: flex; gap: 10px; }
        #question { flex: 1; padding: 10px; border-radius: 6px; border: 1px solid var(--border); font-size: 1em; background: var(--surface); color: var(--text); }
        .btn-primary { padding: 10px 20px; background: var(--btn); color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 1em; }
        .btn-primary:hover { background: var(--btn-hover); }
        .btn-secondary { padding: 10px 20px; background: var(--secondary); color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 1em; }
        .btn-secondary:hover { background: var(--secondary-hover); }
        #history-box { background: var(--surface); border-radius: 0 8px 8px 8px; padding: 20px; height: 430px; overflow-y: auto; border: 1px solid var(--border); }
        #search-area { display: flex; gap: 10px; margin-bottom: 15px; }
        #search-input { flex: 1; padding: 10px; border-radius: 6px; border: 1px solid var(--border); font-size: 1em; background: var(--surface); color: var(--text); }
        .history-item { border-bottom: 1px solid var(--border); padding: 12px 0; }
        .history-item:last-child { border-bottom: none; }
        .history-ts { font-size: 0.8em; color: var(--subtext); margin-bottom: 4px; }
        .history-q { font-weight: bold; margin-bottom: 6px; }
        .history-a { font-size: 0.9em; color: var(--subtext); white-space: pre-wrap; max-height: 80px; overflow: hidden; }
    </style>
</head>
<body>
    <div class="header">
        <h1>🤖 Ask Claude</h1>
        <button class="dark-toggle" id="theme-btn" onclick="toggleDark()">🌙 Dark Mode</button>
    </div>

    <div class="tabs">
        <button class="tab active" id="tab-chat" onclick="switchTab('chat')">💬 Chat</button>
        <button class="tab inactive" id="tab-history" onclick="switchTab('history')">📚 History</button>
    </div>

    <!-- Chat Panel -->
    <div id="chat-panel" class="panel active">
        <div id="chat-box"></div>
        <div id="input-area">
            <input type="text" id="question" placeholder="Ask anything..." onkeydown="if(event.key==='Enter') ask()"/>
            <button class="btn-primary" onclick="ask()">Ask</button>
            <button class="btn-secondary" onclick="clearMemory()">Clear Memory</button>
        </div>
    </div>

    <!-- History Panel -->
    <div id="history-panel" class="panel">
        <div id="search-area">
            <input type="text" id="search-input" placeholder="Search your conversation history..." onkeydown="if(event.key==='Enter') searchHistory()"/>
            <button class="btn-primary" onclick="searchHistory()">Search</button>
        </div>
        <div id="history-box"><p style="color:var(--subtext)">Search your past questions and answers above.</p></div>
    </div>

    <script>
        function toggleDark() {
            const html = document.documentElement;
            const dark = html.getAttribute('data-theme') === 'dark';
            html.setAttribute('data-theme', dark ? 'light' : 'dark');
            document.getElementById('theme-btn').textContent = dark ? '🌙 Dark Mode' : '☀️ Light Mode';
        }

        function switchTab(tab) {
            ['chat', 'history'].forEach(t => {
                document.getElementById(t + '-panel').classList.toggle('active', t === tab);
                document.getElementById('tab-' + t).className = 'tab ' + (t === tab ? 'active' : 'inactive');
            });
        }

        async function ask(prefill) {
            const input = document.getElementById('question');
            const chatBox = document.getElementById('chat-box');
            const query = prefill || input.value.trim();
            if (!query) return;

            chatBox.innerHTML += `<div class="question">${escHtml(query)}</div>`;
            chatBox.innerHTML += `<div class="status" id="status">🔍 Searching the web...</div>`;
            input.value = '';
            chatBox.scrollTop = chatBox.scrollHeight;

            try {
                const res = await fetch('/ask', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ question: query })
                });
                const data = await res.json();
                document.getElementById('status')?.remove();

                if (data.sources && data.sources.length) {
                    let srcHtml = '<div class="sources"><strong>🔗 Sources:</strong><br>';
                    data.sources.forEach(s => {
                        srcHtml += `<a href="${escHtml(s.url)}" target="_blank">${escHtml(s.title || s.url)}</a>`;
                    });
                    srcHtml += '</div>';
                    chatBox.innerHTML += srcHtml;
                }

                chatBox.innerHTML += `<div class="answer">${escHtml(data.answer)}</div>`;

                if (data.followups && data.followups.length) {
                    let fHtml = '<div class="followups"><div class="followup-label">💡 You might also ask:</div>';
                    data.followups.forEach(q => {
                        fHtml += `<button class="followup-btn" onclick="ask(${JSON.stringify(q)})">${escHtml(q)}</button>`;
                    });
                    fHtml += '</div>';
                    chatBox.innerHTML += fHtml;
                }
            } catch (e) {
                document.getElementById('status')?.remove();
                chatBox.innerHTML += `<div class="answer" style="color:red">Error: ${e.message}</div>`;
            }

            chatBox.scrollTop = chatBox.scrollHeight;
        }

        async function clearMemory() {
            await fetch('/clear', { method: 'POST' });
            document.getElementById('chat-box').innerHTML += `<div class="status">🧹 Memory cleared — starting fresh!</div>`;
        }

        async function searchHistory() {
            const q = document.getElementById('search-input').value.trim();
            if (!q) return;
            const res = await fetch('/search-history', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ query: q })
            });
            const data = await res.json();
            const box = document.getElementById('history-box');
            if (!data.results.length) {
                box.innerHTML = '<p style="color:var(--subtext)">No results found.</p>';
                return;
            }
            box.innerHTML = data.results.map(r => `
                <div class="history-item">
                    <div class="history-ts">${escHtml(r.timestamp)}</div>
                    <div class="history-q">Q: ${escHtml(r.question)}</div>
                    <div class="history-a">${escHtml(r.answer)}</div>
                </div>
            `).join('');
        }

        function escHtml(str) {
            return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
        }
    </script>
</body>
</html>
"""

# --- Database ---

def init_db():
    conn = sqlite3.connect("history.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        question TEXT,
        answer TEXT,
        sources TEXT
    )""")
    conn.commit()
    conn.close()

def save_to_db(question, answer, sources):
    conn = sqlite3.connect("history.db")
    c = conn.cursor()
    c.execute(
        "INSERT INTO conversations (timestamp, question, answer, sources) VALUES (?, ?, ?, ?)",
        (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), question, answer, str(sources))
    )
    conn.commit()
    conn.close()

def search_db(query):
    conn = sqlite3.connect("history.db")
    c = conn.cursor()
    c.execute(
        """SELECT timestamp, question, answer FROM conversations
           WHERE question LIKE ? OR answer LIKE ?
           ORDER BY timestamp DESC LIMIT 15""",
        (f"%{query}%", f"%{query}%")
    )
    results = c.fetchall()
    conn.close()
    return results

# --- Routes ---

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/ask", methods=["POST"])
def ask():
    query = request.json.get("question", "").strip()
    if not query:
        return jsonify({"answer": "Please ask a question.", "sources": [], "followups": []})

    search_results = tavily_client.search(query=query, max_results=4)
    sources = [{"url": r["url"], "title": r.get("title", r["url"])} for r in search_results["results"]]
    context = "\n\n".join([
        f"Title: {r.get('title', '')}\nURL: {r['url']}\n{r['content']}"
        for r in search_results["results"]
    ])

    conversation_history.append({
        "role": "user",
        "content": f"Question: {query}\n\nSearch results:\n{context}"
    })

    message = anthropic_client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1200,
        system=SYSTEM_PROMPT,
        messages=conversation_history
    )

    full_response = message.content[0].text
    conversation_history.append({"role": "assistant", "content": full_response})

    # Split answer from follow-up questions
    followups = []
    answer_parts = []
    in_followups = False

    for line in full_response.split("\n"):
        stripped = line.strip()
        if stripped.upper().startswith("FOLLOWUPS:"):
            in_followups = True
        elif in_followups and stripped.startswith("- "):
            followups.append(stripped[2:].strip())
        elif not in_followups:
            answer_parts.append(line)

    answer = "\n".join(answer_parts).strip() or full_response

    save_to_db(query, answer, sources)

    return jsonify({"answer": answer, "sources": sources, "followups": followups})

@app.route("/clear", methods=["POST"])
def clear():
    conversation_history.clear()
    return jsonify({"status": "cleared"})

@app.route("/search-history", methods=["POST"])
def search_history():
    query = request.json.get("query", "")
    results = search_db(query)
    return jsonify({
        "results": [{"timestamp": r[0], "question": r[1], "answer": r[2]} for r in results]
    })

if __name__ == "__main__":
    init_db()
    app.run(debug=True)