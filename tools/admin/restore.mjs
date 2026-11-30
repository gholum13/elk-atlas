// Open a Big Game Atlas backup (.bga, from the Admin stats job's artifacts) and optionally put data back.
//   BACKUP_KEY=... node restore.mjs big-game-atlas-2026-11-30.bga            -> list what's in it
//   BACKUP_KEY=... node restore.mjs FILE --json out.json                       -> write the decrypted data as JSON
//   BACKUP_KEY=... FIREBASE_SA="$(cat key.json)" node restore.mjs FILE --group ABCDEFGH
//                                                                              -> put one hunt or camp back
//   ... --path users/UID                                                       -> put back docs under a path prefix
// Restoring writes the backed-up documents over what's there now (other documents are left alone).
// Deleted guest logins are not recreated; their member docs come back and still show in the group.
import { readFileSync, writeFileSync } from 'node:fs';
import { scryptSync, createDecipheriv } from 'node:crypto';
import { gunzipSync } from 'node:zlib';

const [file, ...args] = process.argv.slice(2);
const opt = n => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : null; };
if (!file || !process.env.BACKUP_KEY) { console.error('usage: BACKUP_KEY=... node restore.mjs FILE [--json out.json] [--group CODE] [--path PREFIX]'); process.exit(1); }

export function open(buf, key) {
  if (buf.subarray(0, 4).toString() !== 'BGA1') throw new Error('Not a Big Game Atlas backup');
  const salt = buf.subarray(4, 20), iv = buf.subarray(20, 32), tag = buf.subarray(32, 48), ct = buf.subarray(48);
  const d = createDecipheriv('aes-256-gcm', scryptSync(key, salt, 32), iv); d.setAuthTag(tag);
  return JSON.parse(gunzipSync(Buffer.concat([d.update(ct), d.final()])).toString());
}
let B;
try { B = open(readFileSync(file), process.env.BACKUP_KEY); } catch (e) { console.error('Could not open the backup (wrong BACKUP_KEY or damaged file): ' + e.message); process.exit(1); }

const groups = new Map();
for (const x of B.docs) { const p = x.p.split('/'); if (p[0] === 'groups') { const g = groups.get(p[1]) || { docs: 0, name: '' }; g.docs++; if (p[2] === 'meta' && p[3] === 'hunt') g.name = x.d.name || ''; groups.set(p[1], g); } }
console.log(`Backup from ${new Date(B.at).toISOString()}: ${B.docs.length} documents, ${B.users.length} logins, ${groups.size} hunts and camps`);

if (opt('--json')) { writeFileSync(opt('--json'), JSON.stringify(B, null, 1)); console.log('Wrote ' + opt('--json')); }
const prefix = opt('--group') ? 'groups/' + opt('--group') + '/' : opt('--path');
if (!prefix) { if (!opt('--json')) for (const [c, g] of groups) console.log(`  ${c}  ${g.name || '(no name)'}  ${g.docs} docs`); process.exit(0); }

const { initializeApp, cert } = await import('firebase-admin/app');
const { getFirestore, Timestamp, GeoPoint } = await import('firebase-admin/firestore');
const db = getFirestore(initializeApp({ credential: cert(JSON.parse(process.env.FIREBASE_SA || '{}')) }));
const de = v => {
  if (v === null || typeof v !== 'object') return v;
  if (Array.isArray(v)) return v.map(de);
  if (v.__t === 'ts') return new Timestamp(v.s, v.n);
  if (v.__t === 'geo') return new GeoPoint(v.la, v.lo);
  if (v.__t === 'b64') return Buffer.from(v.d, 'base64');
  if (v.__t === 'ref') return db.doc(v.p);
  const o = {}; for (const [k, x] of Object.entries(v)) o[k] = de(x); return o;
};
const todo = B.docs.filter(x => x.p.startsWith(prefix));
if (!todo.length) { console.error('Nothing in the backup under ' + prefix); process.exit(1); }
for (let i = 0; i < todo.length; i += 400) { const b = db.batch(); for (const x of todo.slice(i, i + 400)) b.set(db.doc(x.p), de(x.d)); await b.commit(); }
if (opt('--group')) await db.doc('deleted/' + opt('--group')).delete().catch(() => {});
console.log(`Restored ${todo.length} documents under ${prefix}`);
process.exit(0);
