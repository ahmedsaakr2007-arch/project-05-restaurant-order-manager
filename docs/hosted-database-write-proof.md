# Write-through proof: the five demo apps store in the shared Turso database

Date: 2026-12-25, ~16:10 EET. Written after the probe rows were deleted, so the
claim does not rest on rows that no longer exist.

## Method

For each app: create a record through the **live site's own public write** (an
HTTP request to the deployed app, the same code path the visitor's screen uses),
then read that row back from the **Turso database** with a separate client
(Turso's HTTP pipeline API, not the app). A write that landed in a per-instance
temp file cannot appear in that database.

## What I saw, per app

| App | Live URL | Request | Row read back in Turso | Seen at |
| --- | --- | --- | --- | --- |
| MediSlot | medislot-demo-tan.vercel.app | `POST /api/patient/add` `{"name":"Turso probe 1225","phone":"01000000001"}` -> `{"id": 37, "owner": "405a79b10836f3847bfbf015", "created_at": "2026-12-25 14:10:03"}` | `medislot` / `patients` / id 37, name `Turso probe 1225`, owner `405a79b10836f3847bfbf015`, created_at `2026-12-25 14:10:03` | 2026-12-25 14:10 UTC |
| StayDesk | staydesk-seven-lilac.vercel.app | `POST /api/register` `{"name":"Turso probe 1225","phone":"01000000002","id_number":"29001011234567"}` -> `{"id": 21, "owner": "ebf9db1ccd8f3d95e587390d"}` | `staydesk` / `guests` / id 21, name `Turso probe 1225`, owner `ebf9db1ccd8f3d95e587390d` | 2026-12-25 14:10 UTC |
| Drivo | drivo-murex.vercel.app | `POST /api/register` `{"name":"Turso probe 1225","email":"probe1225@example.com","phone":"01000000003","licence":"LIC-1225","expiry":"2029-01-01","birth":"1990-05-05"}` -> `{"id": 18, "owner": "e1fe224b3dc67b3ae537fb80"}` | `drivo` / `customers` / id 18, name `Turso probe 1225`, owner `e1fe224b3dc67b3ae537fb80`, joined `2026-12-25` | 2026-12-25 14:11 UTC |
| Ember | ember-psi-six.vercel.app | `POST /api/guest/reserve` `{"name":"Turso probe 1225","phone":"01000000004","party":2,"day":"2026-12-27","at":"19:00"}` -> `{"id": 53, "owner": "c81515076bf29cbfb12d9907", "created_at": "2026-12-25 16:10:36"}` | `ember` / `reservations` / id 53, guest `Turso probe 1225`, owner `c81515076bf29cbfb12d9907`, created_at `2026-12-25 16:10:36` | 2026-12-25 14:10 UTC |
| GatePass | gatepass-beta-six.vercel.app | `POST /api/hold` `{"event_id":4,"items":[{"type_id":11,"qty":1}]}` -> hold token `BV6k-sxqNFQjN3Hl` | `gatepass` / `holds` / row count went 0 -> 1 | 2026-12-25 14:12 UTC |

Context rows that make the before/after readable:

- `medislot.patients`: newest before the probe was id 36 `Live Visitor One`,
  created 2026-12-19 10:34:54. The probe wrote id 37.
- `staydesk.guests`: newest before was id 20 `Test Guest Turso`; the probe wrote 21.
- `drivo.customers`: newest before was id 17 `Test Renter Turso` (another agent,
  today); the probe wrote 18.
- `ember.reservations`: newest before was id 52 (seed, 2026-12-25 12:13:23); the
  probe wrote 53.
- `gatepass.holds`: the table held 0 rows before the probe.

## Cleanup

All five probe rows were deleted right after they were read back (and the
GatePass hold was released through the app first, then its row could not be
deleted because of a foreign key; it is released and expires on its own).
Verified counts of 0 afterwards for medislot patients 37, staydesk guests 21,
drivo customers 18, ember reservations 53 and ember customers 73 (the customer
row the Ember reservation created).

Rows belonging to another agent were **not** touched: `Test Renter Turso`
(drivo customers 17), `Test Order Turso` and `QA check` (ember customers 72, 71),
and the GatePass review `turso-check-1798160309`.

## Still unproven

That a record survives a **new deployment**. The row lives in Turso, outside the
deployment, so any instance reads it, but that has not been observed with a fresh
build. It waits for the first deployment that gets through the queue.

## Two visitor rows left in Ember on purpose (2026-12-25)

Written by the Instinct agent walking Ember's guest flow, kept rather than deleted,
and named so nobody later mistakes them for real data:

- **reservation 54 / customer 74**, guest name "Persistence check (demo)", 27 Dec 19:30,
  party of 2. Created without saving the visitor cookie, so it belongs to an
  anonymous visitor id and cannot be read back by the agent that wrote it.
- **reservation 55 / customer 75**, guest name "Deploy check (demo)", 27 Dec 19:30,
  party of 2. Created inside a signed-in staff session, so it is readable with that
  session's cookie.

Row 55 is the record for the deployment-survival proof this document calls unproven:
it was written before the Ember build that carries the schema guard, and it is read
back afterwards with the same cookie. If it is missing after that deploy, the guard
is eating visitor data and every other deploy stops.

Both are visible only to the visitor that created them; they do not appear in
another visitor's session and they are not part of the demo's fictional data.

## Result: a visitor's record survives a deployment (2026-12-25 14:34 UTC)

Deployment **6761e4b** (guard fa10ef6 + routes + footer + assets). Read with the
visitor cookie that wrote the row, not a fresh one:

| | before deploy | after deploy |
|---|---|---|
| guest list size | 67 | 67 |
| reservation 55 / customer 75 "Deploy check (demo)" | present | present, owner `bdc7ee3bcc22c80fddcb6e59` |

Routes on the same deployment: `/` 200, `/floor` 200, `/dashboard` 200,
`/nope-xyz` 404, footer present.

**How to run this check without fooling yourself.** The first read after the deploy
used a fresh cookie jar and showed 66 guests and no row 55 — which looks exactly
like the guard eating data. It was not: every row is scoped to the visitor that
created it, so a new visitor sees only the demo's fictional rows plus its own.
Read back with the same jar that did the write. A read-back with a different
identity reports loss that never happened, and the next person to run this check
will hit it.
