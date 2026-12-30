// Tests for the Manage my alerts Worker against a fake Buttondown and a fake waters.json.
// Run: node worker/test/worker.test.mjs
import assert from "node:assert/strict";
import worker from "../src/index.js";

const ID = "sub_01hq3x8k2m9v7c4b6n5t0r2w1y";
const env = { BUTTONDOWN_API_KEY: "test", SITE: "https://site.test", ALLOWED_ORIGINS: "https://stockingreports.com" };
const WATERS = { waters: [
  ["Bog Lake", "X", "Oxford", "lake", 1, "/maine/bog-lake-x/", 0, [], ["Oxford"], "X"],
  ["Fish River", "Y", "Aroostook", "river", 1, "/maine/fish-river-y/", 0, [], ["Aroostook", "Penobscot"], "Y"],
] };

let sub, mode, calls;
function reset(tags, m = "replace") {
  sub = { id: ID, email_address: "daniel@example.com", type: "regular", tags: [...tags] };
  mode = m; calls = [];
}
globalThis.fetch = async (url, init = {}) => {
  url = String(url); calls.push([init.method || "GET", url]);
  if (url === "https://site.test/maine/waters.json") return new Response(JSON.stringify(WATERS));
  if (url.endsWith(`/subscribers/${ID}`)) {
    if ((init.method || "GET") === "GET") return new Response(JSON.stringify(sub));
    const body = JSON.parse(init.body);
    sub.tags = mode === "merge" ? [...new Set([...sub.tags, ...body.tags])] : body.tags;
    return new Response(JSON.stringify(sub));
  }
  if (url.includes("/subscribers/")) return new Response("{}", { status: 404 });
  throw new Error("unexpected fetch " + url);
};
const req = (method, id = ID, body, origin = "https://stockingreports.com") =>
  new Request(`https://api.test/v1/manage/${id}`, { method, headers: { origin, "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined });
const call = async (...a) => { const r = await worker.fetch(req(...a), env); return [r.status, await r.json(), r]; };

// 1. Read: waters, counties (both :lakes and :rivers = all), other tags hidden, email masked
reset(["water:bog-lake-x", "county:oxford:rivers", "county:aroostook:lakes", "county:aroostook:rivers", "admin"]);
let [s, d, r] = await call("GET");
assert.equal(s, 200);
assert.deepEqual(d.waters, ["bog-lake-x"]);
assert.deepEqual(d.counties, [{ county: "aroostook", kind: "" }, { county: "oxford", kind: "rivers" }]);
assert.equal(d.email_hint, "da•••@example.com");
assert.equal(r.headers.get("access-control-allow-origin"), "https://stockingreports.com");
assert.ok(!JSON.stringify(d).includes("admin"), "other tags are never exposed");

// 2. Save: drop a water, add one, change a county's kind; the admin tag survives
[s, d] = await call("PUT", ID, { waters: ["fish-river-y"], counties: [{ county: "oxford", kind: "" }, { county: "penobscot", kind: "lakes" }] });
assert.equal(s, 200, JSON.stringify(d));
assert.deepEqual([...sub.tags].sort(), ["admin", "county:oxford", "county:penobscot:lakes", "water:fish-river-y"]);

// 3. Unknown new water or county is refused (and nothing is written)
const before = [...sub.tags];
[s, d] = await call("PUT", ID, { waters: ["made-up-pond"], counties: [] });
assert.equal(s, 400); assert.equal(d.error, "unknown_water"); assert.deepEqual(sub.tags, before);
[s, d] = await call("PUT", ID, { waters: [], counties: [{ county: "narnia", kind: "" }] });
assert.equal(s, 400); assert.equal(d.error, "unknown_county");
[s, d] = await call("PUT", ID, { waters: [], counties: [{ county: "oxford", kind: "ponds" }] });
assert.equal(s, 400);
[s, d] = await call("PUT", ID, { waters: ["water:evil"], counties: [] });
assert.equal(s, 400);

// 4. A water the subscriber already has can be kept even if it left the site
reset(["water:old-pond-z"]);
[s, d] = await call("PUT", ID, { waters: ["old-pond-z", "bog-lake-x"], counties: [] });
assert.equal(s, 200, JSON.stringify(d));

// 5. If Buttondown merges instead of replacing, we say so instead of claiming success
reset(["water:bog-lake-x"], "merge");
[s, d] = await call("PUT", ID, { waters: [], counties: [] });
assert.equal(s, 502); assert.equal(d.error, "save_mismatch");

// 6b. Tags returned as tag_ ids are mapped back to names
reset([]); sub.tags = ["tag_aaaaaaaaaaaa", "admin"];
const realFetch = globalThis.fetch;
globalThis.fetch = async (url, init = {}) => String(url).endsWith("/tags")
  ? new Response(JSON.stringify({ results: [{ id: "tag_aaaaaaaaaaaa", name: "water:bog-lake-x" }], next: null }))
  : realFetch(url, init);
[s, d] = await call("GET");
assert.deepEqual(d.waters, ["bog-lake-x"]);
globalThis.fetch = realFetch;

// 6. Bad or unknown links, other origins, other paths
assert.equal((await call("GET", "not-an-id"))[0], 404);
assert.equal((await call("GET", "sub_01hq3x8k2m9v7c4b6n5t0r2w9z"))[0], 404);
assert.equal((await call("GET", "sub_../../emails"))[0], 404);
reset([]); [s, d, r] = await call("GET", ID, undefined, "https://evil.example");
assert.equal(r.headers.get("access-control-allow-origin"), null);
const other = await worker.fetch(new Request("https://api.test/v1/subscribers"), env);
assert.equal(other.status, 404);
assert.ok(!calls.some(([m, u]) => u.includes("/emails")), "never touches sending");

// 7. A Buttondown failure says which step, and never echoes the key
const rf = globalThis.fetch;
globalThis.fetch = async (url) => String(url).includes("/subscribers/") ? new Response("{}", { status: 401 }) : rf(url);
[s, d] = await call("GET");
assert.equal(s, 502); assert.equal(d.step, "subscriber_401"); assert.equal(d.has_key, true);
assert.ok(!JSON.stringify(d).includes("test"), "key never in the response");
globalThis.fetch = rf;

// 8. A second state: its ids name the state, and same-named places never mix with Maine's
const VT = { waters: [["Bog Lake", "Z", "Oxford", "lake", 1, "/vermont/bog-lake-x/", 0, [], ["Oxford"], "Z"]] };
const env2 = { ...env, STATES: "maine, vermont" };
const f8 = globalThis.fetch;
globalThis.fetch = async (url, init = {}) => String(url) === "https://site.test/vermont/waters.json" ? new Response(JSON.stringify(VT)) : f8(url, init);
const fresh = (await import("../src/index.js?second-state")).default;  // its own cache
const call2 = async (...a) => { const r = await fresh.fetch(req(...a), env2); return [r.status, await r.json()]; };
reset(["water:bog-lake-x", "water:vermont:bog-lake-x", "county:oxford:lakes", "county:vermont:oxford:rivers", "county:a:b:c"]);
[s, d] = await call2("GET");
assert.deepEqual(d.waters, ["bog-lake-x", "vermont:bog-lake-x"]);
assert.deepEqual(d.counties, [{ county: "oxford", kind: "lakes" }, { county: "vermont:oxford", kind: "rivers" }]);
[s, d] = await call2("PUT", ID, { waters: ["vermont:bog-lake-x"], counties: [{ county: "vermont:oxford", kind: "" }] });
assert.equal(s, 200, JSON.stringify(d));
assert.deepEqual([...sub.tags].sort(), ["county:a:b:c", "county:vermont:oxford", "water:vermont:bog-lake-x"], "Maine's dropped, Vermont's kept, unknown tag left alone");
[s, d] = await call2("PUT", ID, { waters: ["vermont:fish-river-y"], counties: [] });
assert.equal(s, 400, "a Maine water isn't a Vermont one");
reset([]); [s, d] = await call("PUT", ID, { waters: ["vermont:bog-lake-x"], counties: [] });
assert.equal(s, 400, "a state that isn't live is refused");
globalThis.fetch = f8;

console.log("worker: all tests passed");
