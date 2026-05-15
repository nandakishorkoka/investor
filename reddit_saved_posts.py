from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import praw
from dotenv import load_dotenv
from praw.models import Submission


DEFAULT_OUTPUT = Path("data/reddit_saved_posts.jsonl")
DEFAULT_STATE = Path("data/reddit_saved_posts_state.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export saved Reddit posts and remember the newest post seen."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"JSONL file to append saved posts to. Default: {DEFAULT_OUTPUT}",
    )
    parser.add_argument(
        "--state",
        type=Path,
        default=DEFAULT_STATE,
        help=f"JSON state file that stores the last retrieved post. Default: {DEFAULT_STATE}",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum saved items to scan. Omit to scan everything Reddit returns.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be exported without writing output or state files.",
    )
    return parser.parse_args()


def required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def build_reddit_client() -> praw.Reddit:
    load_dotenv()
    return praw.Reddit(
        client_id=required_env("REDDIT_CLIENT_ID"),
        client_secret=required_env("REDDIT_CLIENT_SECRET"),
        username=required_env("REDDIT_USERNAME"),
        password=required_env("REDDIT_PASSWORD"),
        user_agent=os.getenv(
            "REDDIT_USER_AGENT",
            "saved-post-exporter by u/unknown",
        ),
    )


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(f"{path.suffix}.tmp")
    temporary_path.write_text(
        json.dumps(state, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def load_exported_fullnames(path: Path) -> set[str]:
    if not path.exists():
        return set()

    fullnames: set[str] = set()
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            fullname = record.get("fullname")
            if isinstance(fullname, str):
                fullnames.add(fullname)
    return fullnames


def post_to_record(post: Submission) -> dict[str, Any]:
    return {
        "fullname": post.fullname,
        "id": post.id,
        "title": post.title,
        "subreddit": str(post.subreddit),
        "author": str(post.author) if post.author else None,
        "url": post.url,
        "permalink": f"https://www.reddit.com{post.permalink}",
        "selftext": post.selftext,
        "created_utc": post.created_utc,
        "score": post.score,
        "over_18": post.over_18,
        "spoiler": post.spoiler,
        "link_flair_text": post.link_flair_text,
        "saved": post.saved,
        "exported_at": datetime.now(UTC).isoformat(),
    }


def append_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")


def sync_saved_posts(args: argparse.Namespace) -> int:
    reddit = build_reddit_client()
    authenticated_user = reddit.user.me()
    if authenticated_user is None:
        raise RuntimeError("Reddit authentication failed.")

    state = load_state(args.state)
    last_fullname = state.get("latest_post_fullname")
    already_exported = load_exported_fullnames(args.output)

    newest_post_fullname: str | None = None
    new_posts: list[dict[str, Any]] = []
    scanned_items = 0
    skipped_comments = 0
    found_previous_latest = False

    for saved_item in authenticated_user.saved(limit=args.limit):
        scanned_items += 1

        if not isinstance(saved_item, Submission):
            skipped_comments += 1
            continue

        if newest_post_fullname is None:
            newest_post_fullname = saved_item.fullname

        if saved_item.fullname == last_fullname:
            found_previous_latest = True
            break

        if saved_item.fullname in already_exported:
            continue

        new_posts.append(post_to_record(saved_item))

    if args.dry_run:
        print(
            f"Dry run: found {len(new_posts)} new saved posts "
            f"after scanning {scanned_items} saved items."
        )
        return 0

    if new_posts:
        # Reddit returns newest first; append oldest first so the JSONL file reads forward.
        append_jsonl(args.output, list(reversed(new_posts)))

    if newest_post_fullname:
        state.update(
            {
                "latest_post_fullname": newest_post_fullname,
                "last_checked_at": datetime.now(UTC).isoformat(),
                "last_scan_found_previous_latest": found_previous_latest,
            }
        )
        write_state(args.state, state)

    print(f"Authenticated as u/{authenticated_user}.")
    print(f"Scanned {scanned_items} saved items; skipped {skipped_comments} comments.")
    print(f"Exported {len(new_posts)} new saved posts to {args.output}.")
    if newest_post_fullname:
        print(f"Remembered latest saved post: {newest_post_fullname}.")
    else:
        print("No saved posts found.")
    return 0


def main() -> None:
    args = parse_args()
    raise SystemExit(sync_saved_posts(args))


if __name__ == "__main__":
    main()
