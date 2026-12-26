"""Read public profile data from the GitHub GraphQL API."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

API_URL = "https://api.github.com/graphql"
MAX_RESPONSE_BYTES = 5_000_000
LOGIN_PATTERN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")


class GitHubError(RuntimeError):
    """A failure whose message is safe to print in a public build log."""


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, so the token is only ever sent to api.github.com."""

    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirects)


def graphql(query: str, variables: dict) -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise GitHubError("GITHUB_TOKEN is not available.")
    request = urllib.request.Request(
        API_URL,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "github-profile-cards",
        },
    )
    # Response bodies and headers stay out of the messages: Actions logs are public.
    try:
        with _opener.open(request, timeout=30) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise GitHubError(f"GitHub request failed with HTTP {exc.code}.") from None
    except OSError as exc:
        raise GitHubError(f"Could not reach GitHub ({type(exc).__name__}).") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise GitHubError("GitHub response was larger than expected.")
    try:
        result = json.loads(raw)
    except ValueError:
        raise GitHubError("GitHub response was not valid JSON.") from None
    if result.get("errors"):
        kinds = sorted({str(error.get("type", "UNKNOWN")) for error in result["errors"]})
        raise GitHubError(f"GitHub GraphQL errors: {kinds!r}")
    return result["data"]


def fetch(login: str) -> dict:
    if not LOGIN_PATTERN.fullmatch(login):
        raise GitHubError("PROFILE_USERNAME is not a valid GitHub username.")
    user = graphql(
        """query($login: String!) { user(login: $login) {
          followers { totalCount }
          contributionsCollection { contributionYears }
          repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
            nodes { languages(first: 20) { edges { size node { name } } } }
          } } }""",
        {"login": login},
    )["user"]
    if not user:
        raise GitHubError("GitHub user was not found.")

    years = sorted(int(y) for y in user["contributionsCollection"]["contributionYears"])
    fields = " ".join(
        f"""y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z") {{
          contributionCalendar {{ totalContributions
            weeks {{ contributionDays {{ date contributionCount }} }} }} }}"""
        for y in years
    )
    by_year = graphql(
        f"query($login: String!) {{ user(login: $login) {{ {fields} }} }}", {"login": login}
    )["user"]

    languages: dict[str, int] = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            languages[name] = languages.get(name, 0) + edge["size"]

    return {
        "followers": user["followers"]["totalCount"],
        "languages": languages,
        "years": {y: by_year[f"y{y}"]["contributionCalendar"]["totalContributions"] for y in years},
        "days": {
            day["date"]: day["contributionCount"]
            for c in by_year.values()
            for week in c["contributionCalendar"]["weeks"]
            for day in week["contributionDays"]
        },
    }
