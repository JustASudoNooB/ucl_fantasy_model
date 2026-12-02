# Zero xG game server

The daily trivia keeps its players, groups, questions and scores in a free Supabase project. Everything else on
the site is static files. This folder holds the database setup, `schema.sql`.

## Set-up (once, about 20 minutes)

Keep every key below between Supabase, Google and GitHub. None of them goes into the repository or a chat.

**1. Database.** In the Supabase project: SQL Editor > New query > paste all of `schema.sql` > Run. It should end
with "Success. No rows returned". Running it again later (after an update to the file) is safe and keeps all data.

**2. Google sign-in.**
1. Supabase: Authentication > Sign In / Providers > Google. Copy the *Callback URL* it shows
   (`https://<project>.supabase.co/auth/v1/callback`). Leave the page open.
2. [Google Cloud console](https://console.cloud.google.com): create a project called Zero xG. Open
   *Google Auth Platform* (older consoles: APIs & Services > OAuth consent screen) > Get started. App name
   Zero xG, your email as support and contact email, audience **External**. Then Audience > **Publish app**, so
   anyone can sign in, not only test users. Don't upload a logo; that would start Google's review.
3. Clients > Create client > Web application. Authorized JavaScript origins: `https://justasudonoob.github.io`.
   Authorized redirect URIs: the Supabase callback URL from step 1. Create, then copy the Client ID and the
   Client secret.
4. Back in Supabase's Google page: switch it on, paste the Client ID and Client secret, Save.
5. Supabase: Authentication > URL Configuration. Site URL:
   `https://justasudonoob.github.io/ucl_fantasy_model/trivia/`. Redirect URLs: add
   `https://justasudonoob.github.io/ucl_fantasy_model/**`.

**3. Keys for GitHub.** In Supabase: Project Settings > API Keys (the Project URL is under Data API, or behind the
Connect button). In GitHub: the repository's Settings > Secrets and variables > Actions.

| Where in GitHub | Name | Value | Who sees it |
|---|---|---|---|
| Variables tab | `SUPABASE_URL` | Project URL, `https://<project>.supabase.co` | public, it's in the page |
| Variables tab | `SUPABASE_PUBLISHABLE_KEY` | the publishable key (`sb_publishable_...`), or the legacy `anon` key | public, it's in the page |
| Secrets tab | `SUPABASE_SECRET_KEY` | the secret key (`sb_secret_...`), or the legacy `service_role` key | only the trivia workflow |

The publishable key only lets the page call the game's functions, which check who is asking. The secret key can
write questions, so it lives only in GitHub's secrets. If it ever leaks, roll it in Supabase and update the secret.

**4. Start it.** GitHub > Actions > trivia > Run workflow. It uploads today's and the next seven days' questions,
then the pages workflow redeploys the site with the keys from step 3. Open
<https://justasudonoob.github.io/ucl_fantasy_model/trivia/>, sign in and pick a name.

## How it runs

- `.github/workflows/trivia.yml` runs `python -m elp trivia` after every league run and at 22:41 IST. It keeps
  questions ready for the next seven days; the set for a day is fixed once that day starts (midnight India time).
- The questions come from match data in `league/data/` (see `league/elp/trivia.py`). The repository is public, so
  the generator picks with a seed derived from the secret key and prints counts only, never questions.
- Players reach the database only through the functions in `schema.sql`: the question text arrives when the
  player starts the clock, the answer after they answer, and scores can't be edited or deleted by players.
- Free tier limits that matter: a project with no activity for a week is paused; the daily upload counts as
  activity. Free projects have no backups.
