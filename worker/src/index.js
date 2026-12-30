// Stocking Reports "Manage my alerts" API (Cloudflare Worker).
//
// The /manage/ page on stockingreports.com calls this with the private subscriber ID from the
// "Manage my alerts" link in each email. It can do exactly two things with the Buttondown key:
//   GET  /v1/manage/<id>  -> that subscriber's waters and Friday counties
//   PUT  /v1/manage/<id>  -> replace that subscriber's waters and counties
// It only touches tags named water:<id> and county:<id>[:lakes|:rivers]. An id is a page slug or county,
// with the state in front except for Maine: "bog-lake-x", "vermont:bog-lake-x" (rule: scraper/states.py). Every other tag,
// the email address, the subscription status and sending are left alone. New waters and counties
// must exist on the site (checked against each state's waters.json); ones a subscriber already has are
// kept even if they've since dropped off the site. After a save it reads the subscriber back and
// fails loudly if Buttondown didn't store exactly what was asked.
//
// Secret: BUTTONDOWN_API_KEY. Vars (wrangler.toml): SITE, ALLOWED_ORIGINS, STATES (live states, comma-separated).

const BD = "https://api.buttondown.com/v1";
// Buttondown ids look like sub_xxxxx (subscribers) and tag_xxxxx (tags); older ones may be UUIDs.
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const ID = (s) => /^sub_[A-Za-z0-9]{8,64}$/.test(s) || UUID.test(s);
const TAG_ID = (s) => /^tag_[A-Za-z0-9]{8,64}$/.test(s) || UUID.test(s);
const SLUG = /^(?:[a-z]+(?:-[a-z]+)*:)?[a-z0-9]+(?:-[a-z0-9]+)*$/;  // optional state in front
const KINDS = ["", "lakes", "rivers"];
const MAX_WATERS = 300, MAX_COUNTIES = 60;

let siteCache = { at: 0, waters: null, counties: null };
let tagCache = { at: 0, names: null };

function json(body, status, cors) {
  return new Response(JSON.stringify(body), {
    status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...cors },
  });
}

function corsFor(req, env) {
  const origin = req.headers.get("origin") || "";
  const ok = (env.ALLOWED_ORIGINS || "").split(",").map((s) => s.trim()).filter(Boolean);
  if (!ok.includes(origin)) return {};
  return { "access-control-allow-origin": origin, "access-control-allow-methods": "GET, PUT, OPTIONS",
           "access-control-allow-headers": "content-type", "access-control-max-age": "86400", vary: "origin" };
}

async function bd(env, method, path, body) {
  const r = await fetch(BD + path, {
    method,
    headers: { authorization: `Token ${(env.BUTTONDOWN_API_KEY || "").trim()}`, "content-type": "application/json", accept: "application/json",
               "user-agent": "stockingreports-api (+https://stockingreports.com)" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await r.text();
  let data = {};
  try { data = text ? JSON.parse(text) : {}; } catch (e) { data = {}; }
  return { status: r.status, data };
}

// Waters and counties that exist on the site (cached for an hour).
async function site(env) {
  if (siteCache.waters && Date.now() - siteCache.at < 3600e3) return siteCache;
  const waters = new Set(), counties = new Set();
  for (const st of (env.STATES || "maine").split(",").map((s) => s.trim()).filter(Boolean)) {
    const r = await fetch(`${env.SITE}/${st}/waters.json`, { cf: { cacheTtl: 3600 } });
    if (!r.ok) throw new Error(`waters_json_${r.status}`);
    const d = await r.json(), prefix = st === "maine" ? "" : st + ":";
    for (const w of d.waters) {
      waters.add(prefix + String(w[5]).split("/").filter(Boolean).pop());
      for (const c of [w[2], ...(w[8] || [])]) if (c) counties.add(prefix + countySlug(c));
    }
  }
  siteCache = { at: Date.now(), waters, counties };
  return siteCache;
}

const countySlug = (c) => String(c).trim().toLowerCase().replace(/\s+/g, "-");

// Buttondown may return tag names or tag ids; map ids to names when needed (cached 10 min).
async function tagNames(env, tags) {
  const raw = (tags || []).map((t) => (typeof t === "string" ? t : t.name || t.id));
  if (!raw.some((t) => TAG_ID(t))) return raw;
  if (!tagCache.names || Date.now() - tagCache.at > 600e3) {
    const names = {};
    let page = "/tags";
    while (page) {
      const r = await bd(env, "GET", page);
      if (r.status !== 200) throw new Error(`tags_${r.status}`);
      for (const t of r.data.results || []) names[t.id] = t.name;
      page = r.data.next ? r.data.next.replace(BD, "") : null;
    }
    tagCache = { at: Date.now(), names };
  }
  return raw.map((t) => tagCache.names[t] || t);
}

// Tags -> {waters, counties}; anything else is "other" and is never changed.
function split(tags) {
  const waters = [], other = [], kinds = {};
  for (const t of tags) {
    const [what, ...rest] = String(t).split(":");
    if (what === "water" && rest[0]) { waters.push(rest.join(":")); continue; }
    // county:<county>, county:<state>:<county>, either with :lakes or :rivers on the end
    const kind = what === "county" && rest.length > 1 && ["lakes", "rivers"].includes(rest[rest.length - 1]) ? rest.pop() : "";
    const id = rest.join(":");
    if (what === "county" && id && rest.length < 3) (kinds[id] = kinds[id] || new Set()).add(kind);
    else other.push(t);
  }
  // county:x, or both :lakes and :rivers, means all waters.
  const counties = Object.keys(kinds).sort().map((c) => {
    const k = kinds[c];
    return { county: c, kind: k.has("") || (k.has("lakes") && k.has("rivers")) ? "" : [...k][0] };
  });
  return { waters: [...new Set(waters)].sort(), counties, other };
}

const tagsFor = (waters, counties) =>
  waters.map((s) => `water:${s}`).concat(counties.map((c) => `county:${c.county}${c.kind ? ":" + c.kind : ""}`));

function hint(email) {  // da•••@gmail.com: enough to recognise, not enough to harvest
  const [u, d] = String(email || "").split("@");
  return d ? `${u.slice(0, 2)}•••@${d}` : "";
}

const STATUS = { regular: "active", premium: "active", unactivated: "unconfirmed", unsubscribed: "unsubscribed" };

async function load(env, id) {
  const r = await bd(env, "GET", `/subscribers/${id}`);
  if (r.status === 404) return null;
  if (r.status !== 200) throw new Error(`subscriber_${r.status}`);
  return r.data;
}

function view(sub, parts) {
  return { email_hint: hint(sub.email_address || sub.email), status: STATUS[sub.type] || "other",
           waters: parts.waters, counties: parts.counties };
}

export default {
  async fetch(req, env) {
    const cors = corsFor(req, env);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    const m = /^\/v1\/manage\/([^/]+)$/.exec(new URL(req.url).pathname);
    if (!m) return json({ error: "not_found" }, 404, cors);
    const id = m[1];
    if (!ID(id)) return json({ error: "bad_link" }, 404, cors);

    try {
      const sub = await load(env, id);
      if (!sub) return json({ error: "bad_link" }, 404, cors);
      const now = split(await tagNames(env, sub.tags));

      if (req.method === "GET") return json(view(sub, now), 200, cors);
      if (req.method !== "PUT") return json({ error: "method" }, 405, cors);

      let body;
      try { body = await req.json(); } catch (e) { return json({ error: "bad_request" }, 400, cors); }
      const waters = Array.isArray(body.waters) ? [...new Set(body.waters.map(String))] : null;
      const counties = Array.isArray(body.counties) ? body.counties : null;
      if (!waters || !counties || waters.length > MAX_WATERS || counties.length > MAX_COUNTIES)
        return json({ error: "bad_request" }, 400, cors);

      const known = await site(env);
      const had = new Set(now.waters), hadC = new Set(now.counties.map((c) => c.county));
      for (const s of waters)
        if (!SLUG.test(s) || s.length > 120 || (!had.has(s) && !known.waters.has(s))) return json({ error: "unknown_water", water: s }, 400, cors);
      const seen = new Set(), cs = [];
      for (const c of counties) {
        const slug = String(c && c.county || ""), kind = String(c && c.kind || "");
        if (!SLUG.test(slug) || !KINDS.includes(kind) || seen.has(slug) || (!hadC.has(slug) && !known.counties.has(slug)))
          return json({ error: "unknown_county", county: slug }, 400, cors);
        seen.add(slug); cs.push({ county: slug, kind });
      }
      cs.sort((a, b) => a.county.localeCompare(b.county));
      waters.sort();

      const want = now.other.concat(tagsFor(waters, cs));
      const r = await bd(env, "PATCH", `/subscribers/${id}`, { tags: want });
      if (r.status !== 200) return json({ error: "save_failed", step: `patch_${r.status}` }, 502, cors);

      // Read it back: Buttondown must now hold exactly what we asked for.
      const after = await load(env, id);
      const got = after ? split(await tagNames(env, after.tags)) : null;
      const same = got && JSON.stringify(tagsFor(got.waters, got.counties)) === JSON.stringify(tagsFor(waters, cs))
        && JSON.stringify([...got.other].sort()) === JSON.stringify([...now.other].sort());
      if (!same) return json({ error: "save_mismatch" }, 502, cors);
      return json(view(after, got), 200, cors);
    } catch (e) {
      // Say which step failed (e.g. subscriber_401 = Buttondown refused the key) without anything secret.
      const step = /^[a-z_]+_\d{3}$/.test(e.message) ? e.message : "exception";
      console.error("manage api error", step, e.message);
      return json({ error: "server", step, has_key: !!env.BUTTONDOWN_API_KEY }, 502, cors);
    }
  },
};
