"""Generate every animated SVG used by the profile README."""
from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ElementTree
from datetime import date
from pathlib import Path

from profile_cards.activity import activity_card, languages_card, stats_card, streak_card, years_card
from profile_cards.banners import footer, header, typing
from profile_cards.github_api import GitHubError, fetch
from profile_cards.skills import CURRENT_WORK, DOMAINS, STACKS, button, core_card, domain_card, projects_card, stack_card
from profile_cards.theme import CYAN, INK

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def render(data: dict, today: date) -> dict[str, str]:
    cards = {
        "header": header(), "typing": typing(), "footer": footer(), "core": core_card(), "projects": projects_card(),
        "stats": stats_card(data, today), "streak": streak_card(data, today), "languages": languages_card(data),
        "contribution-counts": years_card(data), "activity": activity_card(data, today),
        "button-github": button("GitHub", "github", INK), "button-linkedin": button("LinkedIn", "linkedin", "#3B9EFF"),
        "button-projects": button("Projects", "git", CYAN),
    }
    cards |= {f"stack-{key}": stack_card(key.capitalize(), chips) for key, chips in STACKS.items()}
    cards |= {f"domain-{key}": domain_card(*value) for key, value in DOMAINS.items()}
    cards["current-work"] = domain_card(*CURRENT_WORK, status="Currently working on")
    return cards


def write(cards: dict[str, str]) -> None:
    for content in cards.values():
        ElementTree.fromstring(content)  # raises if a card is not well-formed
    ASSETS.mkdir(exist_ok=True)
    for name, content in cards.items():
        target = ASSETS / f"{name}.svg"
        draft = target.with_suffix(".tmp")
        draft.write_text(content, encoding="utf-8")
        draft.replace(target)
    print(f"Wrote {len(cards)} cards.")


def main() -> int:
    try:
        data = fetch(os.environ.get("PROFILE_USERNAME", "bhanushuklaa"))
    except GitHubError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    write(render(data, date.today()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
