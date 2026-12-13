"""Post ranked papers to a Discord channel using a secret webhook."""
import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone


def send_discord_digest(papers: list[dict]) -> None:
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url or not papers:
        return
    if not url.startswith("https://discord.com/api/webhooks/"):
        raise RuntimeError("Invalid Discord webhook configuration")

    def post(payload):
        payload["allowed_mentions"] = {"parse": []}
        request = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     "User-Agent": "TITANResearchDigest/1.0"},
            method="POST",
        )
        for attempt in range(5):
            try:
                with urllib.request.urlopen(request, timeout=30):
                    return
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 4:
                    try:
                        delay = float(json.loads(exc.read()).get("retry_after", 2))
                    except (ValueError, TypeError):
                        delay = 2
                    time.sleep(max(0, min(delay, 120)) + 0.5)
                    continue
                raise RuntimeError(f"Discord HTTP error {exc.code}") from None
            except (OSError, ValueError):
                raise RuntimeError("Discord delivery failed") from None

    embeds = []
    for i, paper in enumerate(papers, 1):
        link = paper["url"]
        embeds.append({
            "title": paper["title"][:256],
            "url": link,
            "description": paper["summary"][:700] or "No summary available.",
            "color": 0x5865F2,
            "fields": [
                {"name": "Relevance", "value": f"{paper['score']}/10", "inline": True},
                {"name": "Category", "value": paper["primary_category"][:100], "inline": True},
                {"name": "Authors", "value": ", ".join(paper["authors"][:3])[:300] or "Unknown"},
                {"name": "Links", "value": f"[Abstract]({link}) | [PDF]({link.replace('/abs/', '/pdf/')})"[:500]},
            ],
            "footer": {"text": f"TITAN Research Digest | Paper #{i}"},
        })

    date = datetime.now(timezone.utc).strftime("%B %d, %Y")
    # Three bounded embeds per message stay below Discord's 6000-character limit.
    for offset in range(0, len(embeds), 3):
        payload = {"embeds": embeds[offset:offset + 3]}
        if offset == 0:
            payload["content"] = f"**Daily AI Hardware Digest — {date}**\n{len(papers)} relevant papers found."
        post(payload)
    print(f"Posted {len(papers)} papers to Discord.")
