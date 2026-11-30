// Daily admin stats for Big Game Atlas.
// Run by .github/workflows/admin-stats.yml with a Firebase service-account key in the
// FIREBASE_SA secret and the admins' sign-in emails in ADMIN_EMAILS (comma separated).
// Writes admins/{uid} (who may see the dashboard) and admin/stats (what it shows).
// Passwords are never read: Firebase keeps only one-way hashes, and this script drops
// every field except the ones listed in userRow().
import { initializeApp, cert } from 'firebase-admin/app';
import { getAuth } from 'firebase-admin/auth';
import { getFirestore, FieldValue, Timestamp, GeoPoint } from 'firebase-admin/firestore';
import { scryptSync, randomBytes, createCipheriv } from 'node:crypto';
import { gzipSync } from 'node:zlib';
import { mkdirSync, writeFileSync } from 'node:fs';
import { GoogleAuth } from 'google-auth-library';

const SPARK_FIRESTORE = 1024 ** 3;          // Spark: 1 GiB stored data
const PAGES_SITE = 1e9;                     // GitHub Pages: 1 GB published site
const REPO_SOFT = 1e9;                      // GitHub Pages: source repositories have a recommended limit of 1 GB
const sa = JSON.parse(process.env.FIREBASE_SA || '{}');
if (!sa.project_id) { console.error('FIREBASE_SA secret is missing or not a service-account key'); process.exit(1); }
const app = initializeApp({ credential: cert(sa) });
const auth = getAuth(app), db = getFirestore(app);
const DAYS = Number(process.env.CLEANUP_DAYS ?? 7);  // guest-only groups idle this long are deleted (0 = never)
const MAX_DEL = 50;                                    // at most this many groups per run
const admins = (process.env.ADMIN_EMAILS || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);

// ---- Firestore size estimate (https://firebase.google.com/docs/firestore/storage-size)
const strSz = s => Buffer.byteLength(String(s), 'utf8') + 1;
function valSz(v) {
  if (v === null || v === undefined) return 1;
  if (typeof v === 'boolean') return 1;
  if (typeof v === 'number') return 8;
  if (typeof v === 'string') return strSz(v);
  if (v instanceof Buffer || v instanceof Uint8Array) return v.length;
  if (v && typeof v.toDate === 'function') return 8;                       // Timestamp
  if (v && typeof v.latitude === 'number' && typeof v.longitude === 'number') return 16;
  if (v && typeof v.path === 'string' && v.firestore) return strSz(v.path); // reference
  if (Array.isArray(v)) return v.reduce((a, x) => a + valSz(x), 0);
  if (typeof v === 'object') return Object.entries(v).reduce((a, [k, x]) => a + strSz(k) + valSz(x), 0);
  return 8;
}
const nameSz = path => path.split('/').reduce((a, s) => a + strSz(s), 0) + 16;
// Single-field indexes: every leaf field gets an ascending and a descending entry
// (indexed values are cut at 1500 bytes); array elements get one array-contains entry.
function idxSz(name, obj, pre = '') {
  let t = 0;
  for (const [k, v] of Object.entries(obj || {})) {
    const f = pre + k, base = name + strSz(f) + 32;
    if (v && typeof v === 'object' && !Array.isArray(v) && typeof v.toDate !== 'function' && !(v instanceof Buffer)) t += idxSz(name, v, f + '.');
    else if (Array.isArray(v)) t += v.reduce((a, x) => a + base + Math.min(1500, valSz(x)), 0);
    else t += 2 * (base + Math.min(1500, valSz(v)));
  }
  return t;
}

const kindOf = path => {
  const p = path.split('/');
  if (p[0] === 'groups') return p.length >= 4 ? p[2] : 'groups';           // members, items, photos, meta, claims
  return p[0];                                                            // users, suggestions, admin, admins
};

function add(out, d) {
  const name = nameSz(d.ref.path), data = d.data();
  const k = kindOf(d.ref.path);
  const s = out.size[k] || (out.size[k] = { docs: 0, bytes: 0, idx: 0 });
  s.docs++; s.bytes += name + valSz(data) + 32; s.idx += idxSz(name, data); out.reads++;
  out.docs.push({ path: d.ref.path, data });
}
// Root collections (users, suggestions, admin...) directly; everything under groups/
// through collection-group queries, since group parent docs usually don't exist.
async function walk(out) {
  const subs = new Set(['members', 'items', 'photos', 'meta', 'claims']);
  for (const c of await db.listCollections()) {
    if (c.id === 'groups') {
      const refs = await c.listDocuments();
      for (const r of refs.slice(0, 25)) for (const sc of await r.listCollections()) subs.add(sc.id);
      continue;
    }
    for (const d of (await c.get()).docs) add(out, d);
  }
  for (const id of subs) for (const d of (await db.collectionGroup(id).get()).docs) if (d.ref.path.startsWith('groups/')) add(out, d);
}

function userRow(u, groupsByUid, namesByUid) {
  const prov = (u.providerData || []).map(p => p.providerId);
  const how = prov.includes('google.com') ? 'Google' : prov.includes('password') ? 'Email' : prov.length ? prov.join(', ') : 'Guest';
  const g = groupsByUid.get(u.uid) || { hunts: 0, camps: 0 };
  return {
    uid: u.uid,
    name: u.displayName || [...(namesByUid.get(u.uid) || [])][0] || '',
    email: u.email || '',
    how,
    created: Date.parse(u.metadata.creationTime) || null,
    seen: Date.parse(u.metadata.lastRefreshTime || u.metadata.lastSignInTime) || null,
    hunts: g.hunts, camps: g.camps,
  };
}

// ---- Backup: every Firestore document plus a short account list, gzipped and encrypted
// with AES-256-GCM (key from the BACKUP_KEY secret through scrypt). Restore with restore.mjs.
function ser(v) {
  if (v === null || typeof v !== 'object') return v;
  if (v instanceof Timestamp) return { __t: 'ts', s: v.seconds, n: v.nanoseconds };
  if (v instanceof GeoPoint) return { __t: 'geo', la: v.latitude, lo: v.longitude };
  if (Buffer.isBuffer(v) || v instanceof Uint8Array) return { __t: 'b64', d: Buffer.from(v).toString('base64') };
  if (typeof v.path === 'string' && v.firestore) return { __t: 'ref', p: v.path };
  if (Array.isArray(v)) return v.map(ser);
  const o = {}; for (const [k, x] of Object.entries(v)) o[k] = ser(x); return o;
}
function backup(docs, users) {
  const key = process.env.BACKUP_KEY;
  if (!key) { console.log('backup: skipped (no BACKUP_KEY secret)'); return { skipped: 'no BACKUP_KEY secret' }; }
  const body = gzipSync(Buffer.from(JSON.stringify({
    v: 1, at: Date.now(),
    docs: docs.map(d => ({ p: d.path, d: ser(d.data) })),
    users: users.map(u => ({ uid: u.uid, email: u.email || '', name: u.displayName || '', prov: (u.providerData || []).map(p => p.providerId), created: u.metadata.creationTime })),
  })));
  const salt = randomBytes(16), iv = randomBytes(12), k = scryptSync(key, salt, 32);
  const c = createCipheriv('aes-256-gcm', k, iv), ct = Buffer.concat([c.update(body), c.final()]);
  const out = Buffer.concat([Buffer.from('BGA1'), salt, iv, c.getAuthTag(), ct]);
  const dir = process.env.BACKUP_DIR || 'backup'; mkdirSync(dir, { recursive: true });
  const name = `big-game-atlas-${new Date().toISOString().slice(0, 10)}.bga`;
  writeFileSync(dir + '/' + name, out);
  console.log(`backup: ${docs.length} documents, ${(out.length / 1048576).toFixed(2)} MiB encrypted`);
  return { at: Date.now(), docs: docs.length, users: users.length, bytes: out.length, name };
}

// ---- Firestore reads, writes and deletes per day (Pacific time, when Spark's daily quotas reset),
// from Cloud Monitoring. Needs the Monitoring Viewer role on the service account.
const pacDay = t => new Date(t).toLocaleDateString('en-CA', { timeZone: 'America/Los_Angeles' });
async function opsStats(sa) {
  try {
    const client = await new GoogleAuth({ credentials: sa, scopes: ['https://www.googleapis.com/auth/monitoring.read'] }).getClient();
    const end = new Date(), start = new Date(end.getTime() - 9 * 864e5), res = {};
    const series = async type => {
      const q = new URLSearchParams({ filter: `metric.type="${type}"`, 'interval.startTime': start.toISOString(), 'interval.endTime': end.toISOString(), 'aggregation.alignmentPeriod': '3600s', 'aggregation.perSeriesAligner': 'ALIGN_SUM', 'aggregation.crossSeriesReducer': 'REDUCE_SUM' });
      const r = await client.request({ url: `https://monitoring.googleapis.com/v3/projects/${sa.project_id}/timeSeries?${q}` });
      return (r.data.timeSeries || []).flatMap(s => s.points || []);
    };
    for (const [k, names] of Object.entries({ r: ['read_ops_count', 'read_count'], w: ['write_ops_count', 'write_count'], d: ['delete_ops_count', 'delete_count'] })) {
      let pts = [];
      for (const n of names) { pts = await series('firestore.googleapis.com/document/' + n); if (pts.length) break; }
      for (const p of pts) { const day = pacDay(Date.parse(p.interval.startTime)), v = Number(p.value.int64Value ?? p.value.doubleValue ?? 0); (res[day] || (res[day] = { r: 0, w: 0, d: 0 }))[k] += v; }
    }
    const days = Object.keys(res).sort().slice(-8).map(day => ({ day, ...res[day] }));
    return { at: Date.now(), today: pacDay(Date.now()), days, limits: { r: 50000, w: 20000, d: 20000 } };
  } catch (e) {
    const st = e?.response?.status, msg = e?.response?.data?.error?.message || e.message || String(e);
    console.log('ops: ' + (st === 403 ? 'needs the Monitoring Viewer role' : 'unavailable'));
    return { err: st === 403 ? 'perm' : 'other', msg: String(msg).slice(0, 300) };
  }
}

async function main() {
  const t0 = Date.now();
  // Accounts (never the password hash/salt fields)
  const users = [];
  let page;
  do { const r = await auth.listUsers(1000, page); users.push(...r.users); page = r.pageToken; } while (page);

  // Everything in Firestore, for counts and the size estimate
  const out = { size: {}, docs: [], reads: 0 };
  await walk(out);
  const bak = backup(out.docs, users);
  const ops = await opsStats(sa);
  // error reports older than 30 days
  { const old = out.docs.filter(d => d.path.startsWith('errors/') && Number(d.data.at) < Date.now() - 30 * 864e5); for (const d of old) await db.doc(d.path).delete(); out.docs = out.docs.filter(d => !old.includes(d)); }

  // ---- Cleanup: a hunt or camp where nobody has an account and nobody has been active for
  // DAYS days is deleted, with its guests' logins. Groups with any account holder are never touched.
  const day = 864e5, now = Date.now() + Number(process.env.STATS_SHIFT_DAYS || 0) * day; // shift is for testing only
  const authBy = new Map(users.map(u => [u.uid, u]));
  const isAcct = uid => { const u = authBy.get(uid); return !!(u && (u.providerData || []).length); };
  const seenOf = uid => { const u = authBy.get(uid); if (!u) return 0; const m = u.metadata; return Math.max(Date.parse(m.lastRefreshTime || 0) || 0, Date.parse(m.lastSignInTime || 0) || 0, Date.parse(m.creationTime || 0) || 0); };
  const codes = new Set(out.docs.filter(d => d.path.startsWith('groups/')).map(d => d.path.split('/')[1]));
  // Account holders also keep a list of their hunts (users/{uid}.hunts). A group in any account's
  // list counts as having an account holder, even if that person's member doc is under a guest login
  // from another device or an older install.
  const acctCodes = new Map();
  for (const d of out.docs) { const p = d.path.split('/'); if (p[0] !== 'users' || p.length !== 2 || !isAcct(p[1])) continue; for (const h of d.data.hunts || []) if (h && h.code) (acctCodes.get(h.code) || acctCodes.set(h.code, new Set()).get(h.code)).add(p[1]); }
  const ginfo = new Map();
  for (const code of codes) {
    const docs = out.docs.filter(d => d.path.startsWith('groups/' + code + '/'));
    const mem = docs.filter(d => /\/members\/[^/]+$/.test(d.path)).map(d => d.path.split('/')[3]);
    const meta = docs.find(d => d.path.endsWith('/meta/hunt'));
    let last = Number(meta?.data.created) || 0;
    for (const d of docs) { const t = Number(d.data.at) || 0; if (t < now + day && t > last) last = t; }
    for (const uid of mem) last = Math.max(last, seenOf(uid));
    const listed = [...(acctCodes.get(code) || [])];
    for (const uid of listed) last = Math.max(last, seenOf(uid));
    ginfo.set(code, { code, mem, listed, last, acct: mem.some(isAcct) || listed.length > 0, name: String(meta?.data.name || ''), camp: !!meta?.data.camp });
  }
  const stale = DAYS > 0 ? [...ginfo.values()].filter(g => !g.acct && now - g.last > DAYS * day).sort((a, b) => a.last - b.last) : [];
  const cleanup = { at: now, days: DAYS, groups: [], guests: 0, paused: '' };
  if (stale.length > MAX_DEL) cleanup.paused = `${stale.length} groups qualified; only the ${MAX_DEL} oldest were deleted this run`;
  if (stale.length >= 6 && stale.length > ginfo.size / 2 && process.env.CLEANUP_FORCE !== '1') { cleanup.paused = `Skipped: ${stale.length} of ${ginfo.size} groups qualified, which looks wrong. Nothing was deleted. If it's right, set the repository variable CLEANUP_FORCE to 1 for one run.`; stale.length = 0; }
  for (const g of stale.slice(0, MAX_DEL)) {
    await db.recursiveDelete(db.doc('groups/' + g.code));
    await db.doc('deleted/' + g.code).set({ at: now, why: 'guest', days: DAYS });
    cleanup.groups.push({ name: g.name, camp: g.camp, members: g.mem.length, last: g.last });
    out.docs = out.docs.filter(d => !d.path.startsWith('groups/' + g.code + '/'));
    ginfo.delete(g.code);
  }
  // Guest logins idle that long and not in any remaining group (a returning guest just gets a new one)
  const inGroup = new Set([...ginfo.values()].flatMap(g => g.mem));
  const goneGuests = DAYS > 0 ? users.filter(u => !(u.providerData || []).length && now - seenOf(u.uid) > DAYS * day && !inGroup.has(u.uid)).map(u => u.uid) : [];
  for (let i = 0; i < goneGuests.length; i += 1000) await auth.deleteUsers(goneGuests.slice(i, i + 1000));
  for (const uid of goneGuests) { await db.doc('users/' + uid).delete().catch(() => {}); }
  cleanup.guests = goneGuests.length;
  if (goneGuests.length) { const gs = new Set(goneGuests); for (let i = users.length - 1; i >= 0; i--) if (gs.has(users[i].uid)) users.splice(i, 1); out.docs = out.docs.filter(d => !(d.path.startsWith('users/') && gs.has(d.path.split('/')[1]))); }
  // size per kind, recomputed without the deleted docs
  out.size = {};
  for (const d of out.docs) { const name = nameSz(d.path), k = kindOf(d.path), x = out.size[k] || (out.size[k] = { docs: 0, bytes: 0, idx: 0 }); x.docs++; x.bytes += name + valSz(d.data) + 32; x.idx += idxSz(name, d.data); }

  const meta = out.docs.filter(d => /^groups\/[^/]+\/meta\/hunt$/.test(d.path));
  const members = out.docs.filter(d => /^groups\/[^/]+\/members\/[^/]+$/.test(d.path));
  const isCamp = new Map(meta.map(d => [d.path.split('/')[1], !!d.data.camp]));
  const groupsByUid = new Map(), namesByUid = new Map();
  for (const m of members) {
    const [, code, , uid] = m.path.split('/');
    const g = groupsByUid.get(uid) || { hunts: 0, camps: 0 };
    if (isCamp.get(code)) g.camps++; else g.hunts++;
    groupsByUid.set(uid, g);
    if (m.data.name) (namesByUid.get(uid) || namesByUid.set(uid, new Set()).get(uid)).add(String(m.data.name));
  }
  const rows = users.map(u => userRow(u, groupsByUid, namesByUid)).sort((a, b) => (b.created || 0) - (a.created || 0));
  const groups = [...ginfo.values()].map(g => {
    const code = g.code, D = (meta.find(d => d.path.split('/')[1] === code) || { data: {} }).data;
    const docs = out.docs.filter(x => x.path.startsWith('groups/' + code + '/'));
    const by = {}; let bytes = 0;
    for (const x of docs) { const n = nameSz(x.path), b = n + valSz(x.data) + 32 + idxSz(n, x.data), k = kindOf(x.path); bytes += b; const o = by[k] || (by[k] = { docs: 0, bytes: 0 }); o.docs++; o.bytes += b; }
    const kinds = {}; for (const x of docs) if (/\/items\//.test(x.path)) { const k = String(x.data.kind || 'todo'); kinds[k] = (kinds[k] || 0) + 1; }
    const who = [...g.mem, ...g.listed.filter(u => !g.mem.includes(u))].map(uid => { const m = members.find(x => x.path === 'groups/' + code + '/members/' + uid); const u = authBy.get(uid); return { n: String(m?.data.name || u?.displayName || u?.email || ''), acct: isAcct(uid), pins: (m?.data.wps || []).length, ...(m ? {} : { listOnly: true }) }; });
    return { code, name: String(D.name || g.name || ''), camp: !!D.camp, state: D.state || 'CO', created: D.created || null, members: g.mem.length, items: by.items?.docs || 0, photos: by.photos?.docs || 0, bytes, by, kinds, who, last: g.last || null, acct: g.acct, demo: /demo/i.test(String(D.name || '')), nometa: !D.name && !D.created };
  }).sort((a, b) => (b.created || 0) - (a.created || 0));

  let fsDocs = 0, fsBytes = 0, fsIdx = 0;
  for (const s of Object.values(out.size)) { fsDocs += s.docs; fsBytes += s.bytes; fsIdx += s.idx; }

  const pages = Number(process.env.PAGES_BYTES || 0), repo = Number(process.env.REPO_KB || 0) * 1024;

  // Who may open the dashboard
  const adminUids = [];
  for (const e of admins) { try { const u = await auth.getUserByEmail(e); adminUids.push(u.uid); } catch (err) { console.warn('An ADMIN_EMAILS address has no account yet (sign in to the app with it first)'); } }
  const prev = await db.collection('admins').get();
  const batch = db.batch();
  for (const d of prev.docs) if (!adminUids.includes(d.id)) batch.delete(d.ref);
  for (const uid of adminUids) batch.set(db.doc('admins/' + uid), { at: now });

  const stats = {
    at: now, ms: now - t0, reads: out.reads + users.length,
    users: {
      total: users.length,
      accounts: rows.filter(r => r.how !== 'Guest').length,
      guests: rows.filter(r => r.how === 'Guest').length,
      active7: rows.filter(r => r.seen && now - r.seen < 7 * day).length,
      active30: rows.filter(r => r.seen && now - r.seen < 30 * day).length,
      new30: rows.filter(r => r.created && now - r.created < 30 * day).length,
      list: rows.filter(r => r.how !== 'Guest' || r.hunts || r.camps).slice(0, 500),
    },
    groups: {
      hunts: groups.filter(g => !g.camp).length, camps: groups.filter(g => g.camp).length,
      list: groups.slice(0, 500),
    },
    cleanup,
    cleanupDays: DAYS,
    backup: bak,
    ops,
    storage: {
      firestore: { docs: fsDocs, bytes: fsBytes, idx: fsIdx, limit: SPARK_FIRESTORE, plan: 'Firebase Spark (free)', by: out.size },
      pages: { bytes: pages, limit: PAGES_SITE, plan: 'GitHub Pages' },
      repo: { bytes: repo, limit: REPO_SOFT, plan: 'GitHub Pages source' },
    },
  };
  batch.set(db.doc('admin/stats'), stats);
  // A small history for the trend line (one point per run, last 120)
  batch.set(db.doc('admin/history'), { pts: FieldValue.arrayUnion({ t: now, u: users.length, a: stats.users.accounts, h: stats.groups.hunts, c: stats.groups.camps, fs: fsBytes + fsIdx }) }, { merge: true });
  await batch.commit();
  const h = await db.doc('admin/history').get(), pts = (h.data()?.pts || []).sort((a, b) => a.t - b.t);
  if (pts.length > 120) await db.doc('admin/history').set({ pts: pts.slice(-120) });
  if (cleanup.groups.length || cleanup.guests || cleanup.paused) {
    await db.doc('admin/cleanup').set({ runs: FieldValue.arrayUnion({ at: now, groups: cleanup.groups.length, guests: cleanup.guests, paused: cleanup.paused, list: cleanup.groups.map(g => ({ n: g.name, camp: g.camp, m: g.members, last: g.last })) }) }, { merge: true });
  }
  { const c = await db.doc('admin/cleanup').get(), r = (c.data()?.runs || []).sort((a, b) => a.at - b.at); if (r.length > 60) await db.doc('admin/cleanup').set({ runs: r.slice(-60) }); }
  console.log(`cleanup: ${cleanup.groups.length} guest-only groups and ${cleanup.guests} guest logins deleted${cleanup.paused ? ' (' + cleanup.paused + ')' : ''}`);
  console.log(`users ${users.length} (${stats.users.accounts} accounts), hunts ${stats.groups.hunts}, camps ${stats.groups.camps}, firestore ~${((fsBytes + fsIdx) / 1048576).toFixed(1)} MiB in ${fsDocs} docs, admins ${adminUids.length}`);
}
main().catch(e => { console.error(e); process.exit(1); });
