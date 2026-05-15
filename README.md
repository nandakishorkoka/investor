# Reddit Saved Posts Exporter

This project exports saved posts from your Reddit account into a local JSONL file. It remembers the newest saved post from the previous run, so future runs only scan until they reach that post and append newly saved posts.

Saved Reddit comments are skipped because this script is focused on posts.

## Setup

Install dependencies:

```sh
uv sync
```

Create a Reddit script app:

1. Go to <https://www.reddit.com/prefs/apps>.
2. Click **create another app**.
3. Choose **script** as the app type.
4. Use any name, description, and redirect URI. `http://localhost:8080` is fine for the redirect URI even though this script does not use it.
5. After creating the app, copy the short string under the app name as `REDDIT_CLIENT_ID`.
6. Copy the app `secret` as `REDDIT_CLIENT_SECRET`.

Fill in `.env`:

```sh
REDDIT_CLIENT_ID=your_client_id_here
REDDIT_CLIENT_SECRET=your_client_secret_here
REDDIT_USERNAME=your_reddit_username_here
REDDIT_PASSWORD=your_reddit_password_here
REDDIT_USER_AGENT=python:saved-post-exporter:v0.1.0 by u/your_reddit_username_here
```

The `.env` file is ignored by git. Keep it private because it contains your Reddit password and API secret.

## Run

Export saved posts:

```sh
uv run reddit-saved-posts
```

The script writes posts to `data/reddit_saved_posts.jsonl` and state to `data/reddit_saved_posts_state.json`.

Preview without writing files:

```sh
uv run reddit-saved-posts --dry-run
```

Limit how many saved items Reddit scans:

```sh
uv run reddit-saved-posts --limit 100
```

## Notes

Reddit only allows apps to read saved items for the authenticated account. You cannot use these credentials to read another user's saved posts.

On the first run, the script fetches every saved post that Reddit's listing API returns. On later runs, it stops once it reaches the newest post remembered from the previous run.
