# Football Auto Studio

Every day, fully automatic: finds trending football stories, writes an original script (Claude),
records an English voiceover (free Edge TTS), edits the video (free Pexels stock footage + on-screen text),
and schedules **3 uploads/day** on your YouTube channel with title, description and hashtags.

Runs free on **GitHub Actions**. The dashboard (`docs/`) is hosted free on **GitHub Pages**.

## Upload times (Sri Lanka time)
| Slot | SL time | UTC | Type |
|---|---|---|---|
| 1 | 4:30 PM | 11:00 | Short |
| 2 | 8:30 PM | 15:00 | Long (5-6 min) |
| 3 | 11:30 PM | 18:00 | Short |

Change them in `pipeline/config.py` (`SLOTS`, in UTC).

## One-time setup (about 30 minutes)

1. **GitHub**: create a repo (public = unlimited free Actions minutes), upload this folder.
2. **API keys**
   - `ANTHROPIC_API_KEY` from console.anthropic.com
   - `PEXELS_API_KEY` free at pexels.com/api
3. **YouTube access**
   - Google Cloud Console: new project, enable **YouTube Data API v3**
   - OAuth consent screen: External, add yourself as a test user, then set to **In production** (otherwise the token expires in 7 days)
   - Credentials: OAuth client ID, type **Desktop app**, download `client_secret.json`
   - On your PC: `pip install google-auth-oauthlib` then `python get_refresh_token.py client_secret.json`
   - Copy the 3 printed values
4. **GitHub secrets** (Settings, Secrets and variables, Actions): add
   `ANTHROPIC_API_KEY`, `PEXELS_API_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`
5. **Dashboard**: Settings, Pages, deploy from branch `main`, folder `/docs`
6. **Test**: Actions tab, "Daily football videos", Run workflow with **dry_run** ticked. Check the logs.
   Then run it without dry run.

## Important YouTube rules
- **New API projects upload as private-locked** until Google audits it. Apply here (free, takes days):
  https://support.google.com/youtube/contact/yt_api_form . Until then, videos stay private and you can publish them manually from Studio.
- Quota: each upload costs 1,600 units of 10,000/day. 3 uploads/day is fine.
- Add **royalty-free music** (YouTube Audio Library) into `assets/music/` for background music. None = voice only.
- Keep an eye on the first weeks. YouTube demonetizes channels that look mass-produced and repetitive. Review titles and videos in Studio before they go live (they are private until their publish time, so you can edit or delete them).

## Copyright design
- No match footage, no broadcaster clips, no club logos. Visuals = Pexels (free licence) + own text cards.
- Scripts are written fresh from headline facts, never copied from articles.
- Rumours are worded as "reportedly".
- Videos are flagged as containing synthetic (AI) voice.

## Files
- `pipeline/topics.py` trending headlines (RSS) and ranking
- `pipeline/scriptgen.py` Claude script, title, hashtags
- `pipeline/media.py` voiceover and stock footage
- `pipeline/render.py` ffmpeg video and thumbnail
- `pipeline/upload.py` YouTube scheduled upload
- `pipeline/main.py` orchestrates a day
- `docs/index.html` dashboard
