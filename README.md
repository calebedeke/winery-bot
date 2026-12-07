# Winery Concierge Bot (demo)

A website chat assistant for a **fictional** Niagara winery ("Escarpment Ridge Estate
Winery"). It answers visitor questions from the winery's own documents (RAG) and captures
tasting-booking leads.

## Run it

```bash
cd ~/projects/winery-bot
cp .env.example .env           # then paste your API key into .env
.venv/bin/python ingest.py     # build the search index (re-run after editing knowledge/)
.venv/bin/uvicorn server:app --reload
```

Open http://localhost:8000 and click the 💬 button. To chat in the terminal instead:
`.venv/bin/python bot.py`. Booking requests are saved to `leads.jsonl`.

## How it works

```
knowledge/*.md ──ingest.py──▶ chunks ──embed──▶ chroma_db/   (done once)

visitor question ──▶ embed ──▶ find 4 closest chunks ──┐
                                                       ▼
            system prompt + <context>chunks</context> + question ──▶ Claude ──▶ reply
                                                       │
                              (if booking info complete) └─▶ request_tasting_booking tool ──▶ leads.jsonl
```

| File | What it does |
|---|---|
| `knowledge/` | The business's info as plain Markdown. **This is the main thing you change per client.** |
| `ingest.py` | Splits each file at its `##`/`###` headings, so each chunk is one topic (e.g. "Pets"), and stores the chunks in Chroma with local embeddings (free, no extra API key). |
| `bot.py` | Retrieves the top 4 chunks for each question, sends them to Claude with the system prompt, and runs the booking tool when Claude calls it. |
| `server.py` | FastAPI app with one `/api/chat` endpoint and in-memory chat sessions. |
| `static/widget.js` | The chat bubble. Any website can embed it with one `<script>` tag. |
| `static/index.html` | The fake winery homepage used for the demo. |

Key design choices, which you should be able to explain to a client:
- **The bot answers only from your info.** The system prompt tells Claude to use only what's in
  the `<context>` tags and, if the answer isn't there, to give the phone number instead of
  guessing.
- **Chunking by heading.** Business docs are naturally organized by topic, so this
  beats fixed-size chunks. Each chunk is prefixed with `[Doc title > Heading]` so it still
  makes sense when it's retrieved on its own.
- **Lead capture.** A tool with a strict schema means Claude can only "submit" a booking
  once all the fields are filled in. In a real deployment, `save_lead()` would email the owner or
  post to their booking system (Tock, OpenTable, a Google Sheet, Zapier...).
- **Cost.** `effort: "low"` plus prompt caching keeps each reply cheap. Expect about 1 to 3 cents
  per message on Claude Opus 5.5. If the client wants it cheaper, change `MODEL` in
  `bot.py` to `claude-haiku-5-5`.

## Adapting it for a real client (about 2 to 4 hours)

1. Copy their website's text (hours, tastings, FAQ, policies, wine list) into `knowledge/`
   as Markdown with clear `##` headings. Ask them for anything that's missing.
2. In `bot.py`, change `BUSINESS_NAME`, the phone and email in `SYSTEM_PROMPT`, and the booking
   rules.
3. In `widget.js`, change `GREETING`, the suggested-question chips, and `data-color`.
4. Run `ingest.py`, then test 20 or more real questions, including ones the docs *can't*
   answer, to confirm the bot says "I'm not sure" instead of making something up.
5. Deploy (Render or Railway, about $7/month), then give them the one-line embed:
   `<script src="https://their-bot.onrender.com/static/widget.js" data-api="https://their-bot.onrender.com"></script>`

## Before production (when it's for a real paying client)
- Store sessions and leads in a database instead of in memory or a file.
- Email or text new leads to the owner.
- Add rate limiting on `/api/chat` and restrict CORS to the client's domain.
- Log questions the bot couldn't answer. That list tells you what to add to `knowledge/`
  and gives you a reason for a monthly check-in that justifies the retainer.
