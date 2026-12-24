# Slack Job Updates

A GitHub Actions bot that watches [SimplifyJobs/Summer2027-Internships](https://github.com/SimplifyJobs/Summer2027-Internships) and posts each new internship listing to a Slack channel:

> **Acme**
> Software Engineer Intern
> 💻 Software Engineering
> New York, NY · Boston, MA
> [Apply here](https://jobs.example.com/apply)

The category line uses the section names and emoji from Simplify's README (💻 Software Engineering, 🤖 Data Science, AI & Machine Learning, 📈 Quantitative Finance, 🔧 Hardware Engineering, 📱 Product Management). Listings with more than three locations show the first three plus "+ N more". To change the layout, edit `format_listing_message` and `CATEGORY_LABELS` in [`job_bot/slack.py`](job_bot/slack.py).

Every 15 minutes the workflow downloads Simplify's [`listings.json`](https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json), keeps the listings that are active, visible and match your filters, and posts any it hasn't posted before. The ids it has handled are saved in `seen_ids.json`, which the workflow commits back to the repo so the next run remembers them. There's no database and no server, just the script, that file, and GitHub Actions.

**First run:** when there's no `seen_ids.json` yet, the bot records every current listing as seen and posts nothing, so the channel isn't flooded with the backlog of thousands of listings. Only listings added after that get posted.

## Setup

### 1. Create a Slack Incoming Webhook

1. Go to <https://api.slack.com/apps> → **Create New App** → **From scratch**. Name it (for example "Internship Bot") and pick your workspace.
2. In the app's settings, open **Incoming Webhooks** and turn **Activate Incoming Webhooks** on.
3. Click **Add New Webhook to Workspace**, pick the channel to post in, and click **Allow**.
4. Copy the webhook URL (`https://hooks.slack.com/services/...`). Treat it like a password: anyone who has it can post to that channel.

If your workspace requires admin approval for apps, an admin has to approve it first.

### 2. Add the webhook as a repository secret

On GitHub: **Settings → Secrets and variables → Actions → New repository secret**, name it `SLACK_WEBHOOK_URL`, and paste the URL. Or from a terminal (it prompts you to paste the URL, so it doesn't end up in your shell history):

```bash
gh secret set SLACK_WEBHOOK_URL --repo nrgameace/SlackJobUpdates
```

### 3. Turn on the workflow and run it once

```bash
gh workflow enable check_listings.yml --repo nrgameace/SlackJobUpdates
```

```bash
gh workflow run check_listings.yml --repo nrgameace/SlackJobUpdates
```

That first run creates `seen_ids.json` (the baseline). From then on, new listings show up in Slack. You can also start a run any time from the **Actions** tab → **Check internship listings** → **Run workflow**.

## Changing what gets posted

All the settings are at the top of [`check_listings.py`](check_listings.py).

**Categories:** edit `CATEGORIES`. The names must match the `category` field in `listings.json`, which isn't the same as the README's section headings:

| README heading | Name in `listings.json` |
| --- | --- |
| Software Engineering | `Software` |
| Data Science, AI & Machine Learning | `AI/ML/Data` |
| Quantitative Finance | `Quant` |
| Hardware Engineering | `Hardware` |
| Product Management | `Product` |

A few community-submitted listings use the long names instead, so the default list includes both. To post only software and quant roles, for example:

```python
CATEGORIES = ["Software", "Software Engineering", "Quant"]
```

An empty list (`CATEGORIES = []`) posts every category. To see the category names currently in the feed:

```bash
curl -s https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json | python3 -c "import json,sys,collections; print(collections.Counter(x['category'] for x in json.load(sys.stdin)))"
```

**Terms:** `TERMS = ["Summer 2027"]` skips listings for other terms (Fall 2026, Winter 2027, "N/A", and so on). Use `TERMS = []` to post all of them.

**US only:** `US_ONLY = True` skips listings with no US location, such as "Bath, UK", "Toronto, ON, Canada" or "Remote in Canada". A listing with both a US and a foreign location (for example Toronto and New York) is still posted. The rules for recognizing US locations (state codes like "Atlanta, GA", state names, "NYC", "SF", "Remote in USA") are in [`job_bot/locations.py`](job_bot/locations.py). Use `US_ONLY = False` to post listings anywhere.

**Changing a filter never posts the backlog.** The bot records every listing in the feed as seen, including ones your filters skipped, so if you add a category later you only get listings posted after that.

**Posts per run:** Slack takes about one message per second, so a run posts at most `MAX_POSTS_PER_RUN` (25) listings, one per second, and leaves the rest for the next run.

## Changing how often it checks

Edit the `cron` line in [`.github/workflows/check_listings.yml`](.github/workflows/check_listings.yml). Times are in UTC.

| Schedule | `cron` |
| --- | --- |
| Every 15 minutes (default) | `"10,25,40,55 * * * *"` |
| Every 30 minutes | `"10,40 * * * *"` |
| Every hour | `"10 * * * *"` |
| Every 5 minutes (GitHub's minimum) | `"*/5 * * * *"` |

Some things to know about GitHub's scheduler:

- Runs can start several minutes late when GitHub is busy, and the start of the hour is the busiest. That's why the default avoids minute 0.
- Simplify updates `listings.json` about every 30 minutes, around :02 and :32 past the hour, so the :10 and :40 runs pick up new listings within about 10 minutes. Checking more often than every 15 minutes rarely finds anything sooner.
- If scheduled runs never start (only manual runs show up on the Actions tab), push any change to the workflow file, such as editing the `cron` line. That makes GitHub register the schedule again.
- Actions minutes are free and unlimited for **public** repos. A private repo checking every 15 minutes would use about 2,900 minutes a month, more than the 2,000 included with GitHub Free.
- GitHub turns off scheduled workflows in a public repo after 60 days without activity. The bot's own commits normally count as activity, but if the list goes quiet for two months, re-enable the workflow from the Actions tab.

## How it handles failures

- **Can't download the feed:** temporary errors (a server error such as 503, rate limiting, or a network problem) are retried three times, after 5, 15 and 30 seconds. If it still fails, the script logs the error and exits with a failure, and `seen_ids.json` isn't touched. The next run tries again.
- **Slack rejects a message** (for example because of rate limiting): the script stops posting, saves the ids it already posted, and exits with a failure. The listings that weren't posted go out on the next run.
- **Two runs overlapping:** the workflow's `concurrency` setting queues the second run until the first finishes.

GitHub emails you when a run fails, so you'll hear about a problem like an expired webhook.

## Project layout

```
check_listings.py         # settings + main flow (start here)
job_bot/
  listings.py             # download the feed, filter, find new listings
  locations.py            # is a location in the US?
  slack.py                # format and send Slack messages
  state.py                # read/write seen_ids.json
  http_client.py          # small standard-library HTTP helpers
tests/                    # pytest unit tests
.github/workflows/check_listings.yml
seen_ids.json             # created by the first run, committed by the workflow
```

The bot itself uses only Python's standard library. To run the tests locally:

```bash
pip install -r requirements-dev.txt && python -m pytest
```

To run the bot locally (posts to your real channel, and creates or updates `seen_ids.json` here):

```bash
SLACK_WEBHOOK_URL='https://hooks.slack.com/services/...' python check_listings.py
```
