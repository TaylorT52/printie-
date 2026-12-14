# Set up remote printing

The website runs on GitHub Pages. Supabase holds a small queue of notes. The
Pi checks that queue over outbound HTTPS and writes each note to the USB
printer at `/dev/usb/lp0`. No login, no router port forwarding.

How access works:

- **The website** uses the public *publishable* key. It can only call
  `submit_job`, which checks a shared passcode, a 1,000-character limit, at
  most 5 notes per minute and at most 20 waiting notes. It cannot read notes.
- **The Pi** uses the *secret* key, which only ever lives in
  `/etc/printie/worker.env` on the Pi. Only that key can pick up notes and mark
  them printed.
- After 20 wrong passcodes in 10 minutes, all sending pauses for 10 minutes.

## 1. Supabase

1. Create a project at https://supabase.com/dashboard. Keep the database
   password private; nothing in Printie uses it.
2. Open **SQL Editor**, paste all of
   [001_print_queue.sql](supabase/migrations/001_print_queue.sql), and run it once.
3. In a new SQL Editor query, set the passcode (at least 6 characters). Run
   the same line again any time to change it:

   ```sql
   select printie.set_passcode('your passcode here');
   ```

   Only a salted hash is stored, but the SQL Editor may keep the query in its
   history. Delete that history entry if that bothers you.
4. From **Project Settings → API Keys**, copy:
   - the project URL, `https://PROJECT.supabase.co` (no trailing slash)
   - the **publishable** key, `sb_publishable_...` (for the website, safe to be public)
   - the **secret** key, `sb_secret_...` (for the Pi only, never in GitHub or chat)

No users or Authentication settings are needed.

## 2. GitHub Pages

The site is built on your Mac into `docs/` and GitHub Pages serves that folder
from `main`. There is no GitHub Actions workflow.

1. Build with the two public values from step 1 (the publishable key, never
   the secret key), then commit and push:

   ```sh
   npm ci
   SUPABASE_URL='https://PROJECT.supabase.co' \
   SUPABASE_PUBLISHABLE_KEY='sb_publishable_...' npm run build:pages
   git add docs && git commit -m "Build website" && git push
   ```

2. In the `printie-` repository: **Settings → Pages → Build and deployment**,
   set the source to **Deploy from a branch**, branch **main**, folder
   **/docs**, and save.
3. After a minute, open `https://taylort52.github.io/printie-/`.

Run the same build command again whenever `web/` changes. The build refuses
anything that is not a publishable key.

## 3. The Pi

The Pi (`plane-pi`) already has the printer working at `/dev/usb/lp0` and a
`printie` user in the `lp` group from the local Wi-Fi page. On the Pi:

```sh
cd ~/printie- && git pull          # or: git clone https://github.com/TaylorT52/printie-.git
sudo bash pi/install.sh
sudo nano /etc/printie/worker.env  # set SUPABASE_URL and SUPABASE_SECRET_KEY
```

The worker uses only Python's standard library. `worker.env` is a systemd
environment file, not a shell script; keep its permissions at `600`.

Only one program should use the printer, so turn off the local page first,
then start the worker:

```sh
sudo systemctl disable --now printie-local
sudo systemctl enable --now printie
sudo journalctl -u printie -f
```

You should see no `Worker paused` lines. If you see `HTTP 401`, check the
secret key; `HTTP 404` usually means the SQL was not run.

## 4. Test

On your phone, turn off Wi-Fi, open the GitHub Pages address, write `hi`,
enter the passcode and press **Send to printer**. It should print within a few
seconds. The passcode is remembered on that device.

## How the worker avoids double prints

The worker checks every 5 seconds and backs off to once a minute if the cloud
is unreachable. It restarts on failure and starts at boot. It records each job
in `/var/lib/printie/jobs.sqlite3` *before* writing to USB, so a restart never
reprints a note. Notes that may or may not have printed (power loss
mid-transfer, for example) are marked `uncertain` and never retried. Unclaimed
notes expire after 24 hours. To see recent notes, use Supabase's
**Table Editor → printie → print_jobs**.

To stop remote printing: `sudo systemctl stop printie`.

## Development checks

```sh
npm ci
npm test                                         # message rules + real SQL in embedded Postgres
python3 -m unittest discover -s tests -p 'test_*.py'
npm run test:browser                             # mocked Supabase, needs Google Chrome
npm run build && npm run preview                 # http://localhost:8080, unconnected
```

The database test runs the migration in PGlite with Supabase's `anon`,
`authenticated` and `service_role` roles modeled locally. It does not replace
the real test in step 4.
