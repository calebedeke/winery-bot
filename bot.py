"""Step 2 of RAG: retrieve relevant chunks, then have Claude answer using only them.

Also gives Claude one tool, `request_tasting_booking`, so the bot can capture leads
(the feature business owners actually pay for). Leads are appended to leads.jsonl.
"""

import json
import os
from datetime import datetime
from pathlib import Path

import anthropic
import chromadb

BASE = Path(__file__).parent
LEADS_FILE = BASE / "leads.jsonl"
MODEL = "claude-opus-5-5"
TOP_K = 4  # how many chunks to retrieve per question

BUSINESS_NAME = "Escarpment Ridge Estate Winery"

SYSTEM_PROMPT = f"""You are the friendly online concierge for {BUSINESS_NAME}, a winery in \
Niagara-on-the-Lake, Ontario. You chat with visitors on the winery's website.

How to answer:
- Answer only from the information inside <context> tags in the conversation. If the answer \
isn't there, say you're not sure and suggest calling 905-555-0142 or emailing \
hello@escarpmentridge.example.com. Never invent prices, hours, or policies.
- Keep replies short and warm: 1 to 4 sentences, like a helpful tasting-room host. Use a short \
bulleted list only when listing several options.
- Guests must be 19+ to taste wine. Don't give advice on drinking and driving other than \
suggesting a tour company or taxi.

Booking requests:
- When a visitor wants to book a tasting, tour, or group visit, collect their name, a phone \
number or email, party size, and preferred date/time. Ask for whatever is missing, a couple of \
items at a time.
- Once you have all four, call the request_tasting_booking tool. Then tell them the team will \
confirm by phone or email within one business day. Don't promise that a slot is confirmed.
- Groups of 25+, weddings and private events go to events@escarpmentridge.example.com instead.

Latency-sensitive; begin your visible answer immediately."""

BOOKING_TOOL = {
    "name": "request_tasting_booking",
    "description": (
        "Send a tasting/tour booking request to the winery staff. Call only once you have the "
        "guest's name, contact info, party size and preferred date/time."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Guest's name"},
            "contact": {"type": "string", "description": "Phone number or email"},
            "party_size": {"type": "integer", "description": "Number of guests"},
            "preferred_datetime": {
                "type": "string",
                "description": "Preferred date and time, as the guest stated it",
            },
            "experience": {
                "type": "string",
                "description": "Which tasting or tour they want, or 'unsure'",
            },
            "notes": {
                "type": "string",
                "description": "Dietary needs, occasion, accessibility, etc. Empty string if none.",
            },
        },
        "required": ["name", "contact", "party_size", "preferred_datetime", "experience", "notes"],
        "additionalProperties": False,
    },
}


class WineryBot:
    def __init__(self) -> None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit(
                "ANTHROPIC_API_KEY is not set. Copy .env.example to .env and paste your key "
                "from https://console.anthropic.com/settings/keys"
            )
        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
        db = chromadb.PersistentClient(path=str(BASE / "chroma_db"))
        self.collection = db.get_collection("winery")

    # ---- Retrieval -------------------------------------------------------
    def retrieve(self, question: str) -> list[str]:
        result = self.collection.query(query_texts=[question], n_results=TOP_K)
        return result["documents"][0]

    # ---- Lead capture tool ----------------------------------------------
    def save_lead(self, lead: dict) -> str:
        lead = {**lead, "received_at": datetime.now().isoformat(timespec="seconds")}
        with LEADS_FILE.open("a") as f:
            f.write(json.dumps(lead) + "\n")
        print(f"[lead captured] {lead}")
        return "Booking request sent to the winery team. They will confirm within one business day."

    # ---- One chat turn ---------------------------------------------------
    def chat(self, history: list, user_message: str) -> str:
        """Add the user's message to `history` (in place), run Claude, return the reply text.

        `history` is append-only: we never edit earlier turns, which keeps the
        prompt cache effective and is required for Claude's thinking blocks.
        """
        context = "\n\n---\n\n".join(self.retrieve(user_message))
        history.append(
            {
                "role": "user",
                "content": f"<context>\n{context}\n</context>\n\nVisitor: {user_message}",
            }
        )

        # Tool loop: usually one pass; two when Claude calls the booking tool.
        for _ in range(4):
            response = self.client.beta.messages.create(
                model=MODEL,
                max_tokens=4000,
                system=SYSTEM_PROMPT,
                tools=[BOOKING_TOOL],
                messages=history,
                output_config={"effort": "low"},  # chat doesn't need deep reasoning
                cache_control={"type": "ephemeral"},  # cache the growing conversation prefix
                # If a safety classifier declines, retry on a suitable model automatically.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            # Keep the full content (including thinking blocks) in history.
            history.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "refusal":
                return "Sorry, I can't help with that one. Please call us at 905-555-0142."

            if response.stop_reason != "tool_use":
                return "".join(b.text for b in response.content if b.type == "text").strip()

            tool_results = []
            for block in response.content:
                if block.type == "tool_use" and block.name == "request_tasting_booking":
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": self.save_lead(dict(block.input)),
                        }
                    )
            history.append({"role": "user", "content": tool_results})

        return "Sorry, something went wrong. Please call us at 905-555-0142."


if __name__ == "__main__":
    # Quick terminal chat for testing: .venv/bin/python bot.py
    from dotenv import load_dotenv

    load_dotenv(BASE / ".env")
    bot = WineryBot()
    history: list = []
    print(f"Chatting with the {BUSINESS_NAME} concierge. Ctrl+C to quit.\n")
    while True:
        try:
            q = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            break
        if q:
            print(f"Bot: {bot.chat(history, q)}\n")
