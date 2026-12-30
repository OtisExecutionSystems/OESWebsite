# OES Product Intelligence v1

This first slice extends the existing content-free OES telemetry contract. Render validates
fixed browser events, the authenticated outbound relay carries them, and OES Core persists
them in its existing bounded SQLite store. No public analytics endpoint exposes the local
database.

## Definitions

- **Website session:** one server-issued, session-cookie-scoped browser session observed by
  the current web-service process. Tabs in the same browser session share it. The public
  runtime counter resets when the service process restarts. The opaque cookie is held only
  in the browser and bounded Render memory; it is never written to telemetry.
- **Visit:** not measured separately in v1. The UI therefore does not label sessions as
  unique people or durable visits.
- **Tap/activation:** one completed DOM `click` on an explicitly instrumented action. Native
  mouse click, touch tap, and keyboard activation all converge on that single event. Pointer
  down, hover, focus, movement, scrolling, coordinates, and key contents are not counted.
- **Interaction:** one accepted fixed-schema product event. A session, Eyeball open, message
  submission, language selection, and link activation are different event types and must not
  be combined as “users.”
- **Returning session/person:** not measured. There is no durable browser identifier or
  fingerprint.

## Fixed contract

Persisted events use the shared telemetry envelope: schema version, random event ID, server
timestamp, fixed event type, optional fixed outcome, and allowlisted dimensions. Product
events add only bounded `product`, `surface`, `platform`, `language`, `product_target`, and
`destination` categories. They contain no session identifier or free-form browser text.

The first measured events are `website_session_started`, `eyeball_opened`,
`eyeball_closed`, `eyeball_message_submitted`, `eyeball_language_changed`,
`testflight_link_activated`, `web_app_link_activated`,
`external_product_link_activated`, and `contact_action_activated`.

Existing authoritative server events remain the source for completed Eyeball responses,
SAFE_ERROR, grounding, capability use, inference attempts, and response latency. The browser
does not duplicate or claim those outcomes.

## Storage and retention

OES Core retains detailed validated events for 30 days and preserves daily aggregate rows
within the bounded database. The database ceiling remains 50 MiB. The first accepted website
session records a separate product-intelligence start timestamp; periods before that date are
not treated as zero-usage history.

## Public counter

The footer shows **SESSIONS THIS SERVICE RUN**. Its number is maintained by the server and is
never accepted from browser JSON. It is real but intentionally process-local and may reset on
deployment or restart. It is not a count of people, lifetime visits, or unique devices.

## Privacy boundary

The system does not collect prompts, responses, Tavily queries or evidence, coordinates, IP
addresses, raw user-agent strings, screen dimensions, keystrokes, cursor positions, emails,
names, URLs, credentials, signatures, or browser fingerprints. Platform and language are
fixed coarse categories reported by the public client and should be treated as approximate.
Geography is not collected in v1 because no existing trusted coarse-region signal was found.

## Future products and model access

Sportfolio and other OES products can later send the same fixed envelope through a
product-specific authenticated ingestion boundary, for example `product=sportfolio`,
`surface=web`, `event=session_started`. Each new event and dimension value must be added to
the shared allowlists; products may not submit arbitrary names or prose.

Public Eyeball must never query telemetry tables. A future public analytics capability may
return reviewed aggregates only. Private Scout may receive a separately authorized,
least-privilege aggregate capability; it must not gain direct database access from this work.

## Affiliate referral clicks

The hub and existing AquaFunded guide use the same product-intelligence session and
event endpoint, not a new service or ads pixel. The new bounded
`affiliate_link_activated` event contains only `product=oeswebsite`, `surface=web`,
`affiliate_target=<approved registry slug>` and `destination=affiliate`. The server
validates the slug against the public registry. Copies, views, URLs, codes, visitor
identifiers, purchases and commissions are not sent as this event. The local Visitor
Intelligence report shows counts per affiliate slug.

The collector advertises transport v3 and keeps the v1 stored envelope. V1
receives its original events. The installed V2 lifecycle collector predates affiliate events, so V2 receives no referral or guide events.
V3 adds the expanded registry, guide-prefixed targets and guide_engagement with
one allowlisted guide_action, product and surface. Upgrade both ends together.
Older collectors cannot persist newer actions and the bounded queue can overflow.
A v3 worker negotiating with a strict older website falls back to v1 or the
original protocol, so affiliate reporting may pause during a partial rollback.

A visit is a session-backed guide load. Banner actions, Discord opens, an
Eyeball help click, a broken-link email action and Aqua step navigation are
clicks only. They do not establish reading, successful help, a failed link,
membership, completed registration, installation, payment or revenue.
The ChaseINGreen App Store uses the existing external product event.
