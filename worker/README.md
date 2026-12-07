# Manage my alerts API (Cloudflare Worker)

Powers https://stockingreports.com/manage/#<subscriber id>, the page linked as "Manage my alerts"
from every alert and Friday county email. It reads and saves one subscriber's `water:` and
`county:` tags in Buttondown and can do nothing else (no other tags, no email changes, no sending).
Code: `src/index.js`. Tests: `node worker/test/worker.test.mjs` (fake Buttondown; no key needed).

## Switches
- The site shows the page, the email links and the new FAQ/privacy wording only when
  `manage_api` in `site/config.json` is set (to `https://api.stockingreports.com`). Empty = off.
- Turn it on only after the Worker answers at https://api.stockingreports.com and a test on the
  preview site works.

## One-time setup (Daniel, Cloudflare dashboard; labels may differ slightly)
1. Workers & Pages → Create → Import a repository → `dkspa1/trout_stalker`.
   Root directory: `worker`. Production branch: `main`. Deploy.
2. The Worker's Settings → Variables and secrets → add a **Secret** named `BUTTONDOWN_API_KEY`
   (the same key as the GitHub secret; Buttondown → Settings → API). Never put it in a file.
3. Settings → Domains & Routes: `api.stockingreports.com` should appear from `wrangler.toml`.
   If not, add it as a Custom domain. This adds one DNS record for `api` only; the main site's
   records are untouched.

After that, every push to `main` that changes `worker/` redeploys it.

## Test after setup
1. In Buttondown, open your test subscriber; its id is the long code in the page address.
2. Visit https://api.stockingreports.com/v1/manage/<that id> → you should see its waters and counties.
3. Set `manage_api` on `staging`, open https://stockingreports-preview.pages.dev/manage/#<id>,
   untick something, Save, and check the tags in Buttondown changed. If the page says
   "Couldn't save" after a save, Buttondown didn't store exactly what was asked (the Worker reads
   it back to check): tell Claude.
