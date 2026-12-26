# Resenha FC online

`.github/workflows/resenha-fc-daily.yml` runs every day at about 7:00 (São Paulo) on GitHub, with no computer on:

1. `seed_cache.py` starts from the published package, so a team without news keeps its last summary.
2. `futebol/atualizar.sh noticias` collects tables, games and headlines (no squads, no DeepSeek).
3. `write_summaries.py` asks Claude for each team's summary, then for the overall one.
4. `futebol/publicar.sh --sem-site --sem-avisar` publishes the package. It never sends push notifications.
5. `daily_video.sh <team>` makes the Instagram pack (reels, story and caption): script (Claude), voice (Gemini), images (Remotion) and
   sound (`mix.py`). The files are on the run's page, under Artifacts.
6. `instagram.py <team>` posts the reel (also in the feed) and the story. Only teams in its `ACCOUNTS`.

Headlines come from the web, so Claude runs without tools and its answers are only used as text. The
video's numbers must be in the day's facts, and a second reading looks for unsupported claims. If the
summaries fail, nothing is published; if the script fails, there is no video that day.

## Setup (once)

| Where | Name | Value |
|---|---|---|
| Secret | `CLAUDE_CODE_OAUTH_TOKEN` | from `claude setup-token` |
| Secret | `GEMINI_API_KEY` | from Google AI Studio |
| Secret | `IG_TOKEN_<TEAM>` | the Instagram account's token (also add the account to `instagram.py`) |
| Variable | `GCP_IDENTITY_PROVIDER` | the provider `online/setup_gcp.sh` prints |
| Variable | `GCP_SERVICE_ACCOUNT` | the account `online/setup_gcp.sh` prints |
| Variable | `RESENHA_FC_DAILY` | `on` starts the daily schedule; anything else stops it |

Test first with **Actions → Resenha FC daily → Run workflow**, leaving *publish* and *post* off.

## Championships

Every video covers every championship the team plays. `campeonatos.json` lists them for each team, with
the fixtures known so far or the debut's date; `season.py` adds ESPN's games, results and new times. The
state championship and the Copinha have an "agenda" scene each while they have games ahead; the others
share the "calendario" one. write_script.py refuses a script that leaves one out. ESPN has no Copinha: its
results come only from the headlines, and its knockout games have to be added to `campeonatos.json`.
A new year, or a new team, needs its championships there.

## The alarm (`alarm/`)

GitHub's own schedule runs hours late or not at all, so a Cloudflare Worker (`resenha-alarm`) starts the workflows: the teams at 06:50
São Paulo time, the news at 06:20 and 18:20, the curiosities at 18:20 (`JOBS` in `worker.js`). It wakes every 10 minutes and, inside a job's window, starts another run only
if none is running or has posted, at most twice after failures. The schedule in the teams' workflow stays as a backup.

    cd alarm && node --test && wrangler deploy
    wrangler secret put GITHUB_TOKEN   # fine-grained: only this repository, Actions read and write; expires 24/12/2027

## Formats (a rule for every video)

- `../REGRAS.md` has the owner's rules, in Portuguese. A new request goes there and into the prompts and the code.
- A video has 1:15 and no subtitles (`Subtitles` in `src/Time.tsx` draws them if a script has `"subtitles": true`).
- Reels and stories are 9:16. The feed and the ads show only the middle 4:5 (y 285 to 1635 of 1920), so every text, crest and
  logo stays inside it, with some 70 px of air: `HEADER`, `TOP`, `BOTTOM` and `Air` in `src/Time.tsx`. A new composition must
  use them too.
- `make_files.sh` makes the files of every video. `feed.mp4` is that middle, 1080x1350, for a post or an ad in the feed.
- A story takes at most 60 s: `story_cut.py` cuts the scenes marked "extra" out of the finished video, and plays it up to 15%
  faster if it is still too long.
- `src/Recap.tsx` is the golden recap of a team's year (`src/times/<team>-recap.json`), under the same rule.

## Crests

A club the site has no crest for (small ones, in the Copinha or a state championship) gets it from `online/escudos/<name>.png`.
When it isn't there, `write_script.py` looks in Wikipedia (`crests.py`) before falling back to the club's name on a plain
badge, and the log says `WITHOUT A CREST`. `python3 online/crests.py` looks for all of `campeonatos.json` at once: check
the files by eye and commit them.

## The news videos (`resenha-news.yml`)

Twice a day, at about 7:00 and 19:00, `daily_news.sh mundo fofocas bolsa novelas` makes the four videos: the scripts and voices at the
same time, the images one after the other. `editions.py` keeps what each edition told (a week of it, in the workflow's cache), the
prompts get it, and the second reading refuses what repeats. Those in `instagram.py`'s `ACCOUNTS` are posted; the others stay on the run's
page. To connect one: its line there, its `IG_TOKEN_<NAME>` secret and that secret's line in the workflow.

The scripts use the Claude subscription, the same limit as the owner's own Claude Code. When it is reached and comes back within 25 minutes,
`claude.py` waits; otherwise the run fails and the alarm tries once more.

- **mundo**: `write_world.py`, `src/Mundo.tsx`. Archive photos from Wikimedia Commons with their credit (`photos.py`; the map when none fits).
- **fofocas**: `write_gossip.py`, `src/Fofocas.tsx`. Only what people said or showed in public: the limits are in `write_gossip.py`.
- **bolsa**: `write_market.py`, `src/Bolsa.tsx`, with the collectors of `../apis/bolsa`. Morning: economy news and the markets abroad. Evening: the
  session's close, or news when there was none. The changes are the ones Yahoo gives, since the closes alone show a dividend as a fall, and the
  dollar's close comes from the press.
- **novelas**: `write_novelas.py`, `src/Novelas.tsx`, with `../apis/novelas`. Morning: last night's chapters. Evening: backstage news and, after a
  warning, a teaser of tonight's. The photos are free ones of the actors: never the networks' pictures.

## The teams' curiosities (`resenha-curiosidades.yml`)

Every day at about 19:00, `daily_news.sh <team>-curiosidade ...` tells a story from each club's past: `write_curiosity.py`, `src/Curiosidade.tsx`.
The topics are in `curiosidades.json`, one a day, with their Wikipedia pages; the number is the days since 26/12/2026, so a day that fails skips
its topic. After the last one Claude picks a page linked from the club's. `NUMBER=5` makes another day's. The first ones (`src/times/*-curiosidade-1.json`)
were made by hand.
