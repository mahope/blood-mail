# Open clients, agent mail products and protocols (research input for the spec)

Research date: 2026-12-22. Factual claims carry source links. Lines marked **Assessment** are our own judgement. "Unverified" means we could not confirm it. Much product and pricing coverage comes from third-party and competitor blogs; treat it as indicative and re-check vendor pages.

**Licence rule for this project (MIT):** code under GPL/AGPL (or other copyleft or restricted terms) must not be copied, ported or used as a template. For those projects we describe observable behaviour and public documentation only. Re-verify licences before adding any dependency.

## A. Open and technical clients

| Project | Licence | Use in an MIT project |
|---|---|---|
| [Thunderbird](https://github.com/thunderbird/thunderbird-desktop) | MPL-2.0 (not verified from a licence file in this pass) | File-level copyleft; do not copy |
| [Thunderbird for Android](https://github.com/thunderbird/thunderbird-android) | Apache-2.0 | OK with notices |
| [Thunderbolt](https://github.com/thunderbird/thunderbolt) | MPL-2.0 | File-level copyleft; do not copy |
| [thunderbird-mcp](https://github.com/TKasperczyk/thunderbird-mcp) | MIT | OK with notices |
| [aerc](https://git.sr.ht/~rjarry/aerc) | [MIT](https://git.sr.ht/~rjarry/aerc/blob/master/LICENSE) | OK with notices |
| [himalaya](https://github.com/pimalaya/himalaya) | [MIT or Apache-2.0](https://github.com/pimalaya/himalaya#license) | OK with notices |
| [Pimalaya io-imap, io-jmap, io-smtp, neverest](https://github.com/pimalaya) | Apache-2.0 (GitHub API) | OK with notices |
| [notmuch](https://github.com/notmuch/notmuch/blob/master/COPYING) | GPL-3.0-or-later | Behaviour only |
| [isync/mbsync](https://isync.sourceforge.io/) | GPL | Behaviour only |
| [mujmap](https://github.com/elizagamedev/mujmap) | GPL-3.0 | Behaviour only |
| [Mailspring](https://github.com/Foundry376/Mailspring) | GPL-3.0 | Behaviour only |
| [Bulwark webmail](https://github.com/bulwarkmail/webmail) | AGPL-3.0-only with an app store exception | Behaviour only |
| [Stalwart](https://github.com/stalwartlabs/stalwart#license) | AGPL-3.0 or proprietary SELv3 | Behaviour only (talk to it over protocols) |
| [rcktsci/jmap-mcp](https://github.com/rcktsci/jmap-mcp) | No licence file found | Do not copy |

### Thunderbird, Thunderbolt, Thundermail
- Exchange: EWS mail support arrived in Thunderbird 145 and Microsoft Graph mail support in [154](https://www.it-connect.tech/thunderbird-154-adds-microsoft-graph-support-for-microsoft-365-accounts/); [shared mailboxes over Graph in 162](https://www.it-connect.tech/thunderbird-162-adds-microsoft-365-shared-mailbox-support-via-microsoft-graph-2/) (third party). The [September 2026 post](https://blog.thunderbird.net/2026/09/thunderbird-desktop-new-protocol-support-microsoft-graph-api/) says Graph and EWS cover email only; calendar and address book are not supported yet.
- JMAP is still "planned" on the [desktop roadmap](https://roadmaps.thunderbird.net/en-US/desktop/). No built-in AI feature was found on it (one search, not proof of absence).
- [Thunderbolt](https://www.theregister.com/2026/04/16/mozilla_thunderbolt_enterprise_ai_client/) is a separate self-hostable enterprise AI client with MCP support, not a mail client.
- Thundermail (paid service, formerly Thunderbird Pro): invite-only early access, about USD 6/month billed yearly, general launch reportedly moved to 2027 ([techaeris](https://techaeris.com/2026/12/01/thundermail-thunderbird-paid-emailservice/), [digitalescapetools](https://digitalescapetools.com/2026/12/thundermail-early-access-6-dollars-launch-2027.html); unverified on the official site). It runs on Stalwart and offers JMAP ([jmap.dev](https://jmap.dev/guides/does-thunderbird-support-jmap/), third party).
- **Assessment:** AI is not being built into the mail client itself; agent access is left to add-ons.

### thunderbird-mcp
[Repository](https://github.com/TKasperczyk/thunderbird-mcp) (MIT; latest release v0.11.0, 2026-12-03, GitHub API).
- Architecture: the add-on runs a localhost HTTP server with session-scoped bearer tokens; a Node stdio bridge connects MCP clients.
- 53 tools across mail, compose, filters, contacts and calendar, plus `getAccountAccess`.
- Safety: a "block skip-review" switch on by default (sends, replies and forwards need human review), `dryRunCompose`, per-account and per-tool access restrictions, contact writes and encrypted-mail reads off by default, sensitive attachment paths refused.
- Limits: batch reads of at most 20 messages (default 10), HTML truncated at 2 MiB, search time budgets and caps.
- **Assessment:** the best open reference for a safety model. 53 tools is a heavy context cost for an agent, and byte-level limits are far too generous to keep output short. It needs a running Thunderbird, so it fits screenless servers poorly.

### himalaya and Pimalaya
- CLI shaped as `<area> <action>` (`envelope list`, `envelope search`, `message read`, `flag add`), `-a` selects the account, `--json` everywhere, a `json-schema` command, and `himalaya mcp`, which is read-only unless `--allow-write` is given ([README](https://github.com/pimalaya/himalaya)).
- Backends: IMAP, SMTP, ManageSieve, JMAP, Gmail API, Microsoft Graph, Maildir, mbox, pimdir; secrets from an external command; OAuth through the separate Ortie tool (same README).
- [Releases](https://github.com/pimalaya/himalaya/releases): v3.0.0 on 2026-11-26; v2.0.0 added Gmail and Graph; 1.0 moved sync and watch to separate projects (Neverest, Mirador). Several breaking changes across versions.
- The [libraries](https://github.com/pimalaya) are Rust, I/O-free with optional std clients. Some have very little adoption (single-digit stars).
- **Assessment:** closest existing thing to our CLI/MCP half. Adopt the command grammar, published JSON schema and read-only-by-default MCP. The libraries are candidate dependencies for a Rust core, but check maturity and API churn first. The README shows no daemon, unified index or approval queue.

### notmuch, mbsync, mujmap
- notmuch: tag-based indexer with fast Xapian search and [no network code](https://notmuchmail.org/); fetching and sending are external.
- mbsync: IMAP/Maildir sync; sensitive to UIDVALIDITY changes, has a Trash race without UIDPLUS, and changes made during a run wait for the next one ([manual](https://isync.sourceforge.io/mbsync.html)).
- mujmap: JMAP-to-notmuch sync; describes itself as early-stage, local tag changes overwrite remote ones, never modifies or deletes message contents ([README](https://github.com/elizagamedev/mujmap)). Last push 2024-07-03 (GitHub API).
- **Assessment:** adopt the model (local index, tags, saved searches as views, small query language). Avoid a three-tool pipeline with separate configs and no shared state.

### aerc
- Terminal client with tabs, embedded editor terminal, patch/diff viewing and patch series handling; IMAP, JMAP and notmuch backends; 0.22.0 dated 2026-07-28 ([changelog](https://github.com/rjarry/aerc/blob/master/CHANGELOG.md)).
- Reported drawbacks: no calendar or PIM, learning curve ([roundup](https://email-tools.me/posts/best-email-clients-developers/), third party). First-hand user complaints: unverified.
- **Assessment:** adopt tabs, keyboard-first commands and first-class patches/diffs.

### Mailspring
- 2.0 reportedly stable from 2026-12-15, adding a calendar and user-described "Views"; AI is opt-in with a bring-your-own OpenRouter key; some features are paid ([article](https://chatgate.ai/post/mailspring-2-0), third party; [releases](https://github.com/Foundry376/Mailspring/releases)). No agent/MCP interface found.
- **Assessment:** shows appetite for user-defined views. Opt-in AI and own key are good defaults.

### Bulwark webmail and Stalwart
- Bulwark: web client speaking JMAP to Stalwart, covering mail, calendar, contacts and files; active in December 2026 ([repository](https://github.com/bulwarkmail/webmail), [1.18.0](https://github.com/bulwarkmail/webmail/releases/tag/1.18.0)). Described as suited to Stalwart users rather than server-agnostic ([review](https://hysenlabs.com/projects/bulwarkmail-webmail), third party).
- Stalwart JMAP: mail, calendars, contacts, files, Sieve, and push over EventSource, WebSocket or Web Push ([docs](https://stalw.art/docs/email/jmap/)). [1.0](https://stalw.art/blog/stalwart-1-0/) added per-client OAuth scoping; calendars track an IETF draft. No first-party MCP server was found; [jmap-mcp](https://github.com/rcktsci/jmap-mcp) is a small community project (15 mail tools, passes the user's API key through).
- **Assessment:** good first JMAP target and CI fixture, run as a separate container. Talking to it over a protocol creates no AGPL obligation for the client (not legal advice).

### What is loved and hated (**Assessment**, based on the above)
- Loved: local speed and search, tags, keyboard flow, plain files and scriptability, patches, self-hosting, own keys.
- Hated or risky: fragile multi-tool setups, breaking config changes, OAuth friction, missing calendar, bolt-on AI upsell.

## B. AI and agent mail products

Two families: **inbox for the agent** (the agent has its own address) and **agent on a human's mailbox** (our case).

| Product | What the agent can do | Permissions and approval | Price (research date) | Reception |
|---|---|---|---|---|
| [AgentMail](https://docs.agentmail.to/permissions) | Own inboxes, send, reply, drafts, webhooks, calendar | `resource_action` permissions (`draft_create`, `draft_send`, `message_send` are separate); keys scoped to org, pod or inbox; child keys cannot exceed the parent; spam, blocked and unauthenticated mail need separate read rights | Free 3 inboxes; USD 20 and 200 tiers ([review](https://www.nocode.mba/articles/agentmail-ai-agent-email), third party) | [HN](https://news.ycombinator.com/item?id=46812608): wish for receive-only starts; abuse concerns |
| [Resend Inboxes](https://resend.com/docs/dashboard/inboxes/introduction) | Hosted addresses, threads, search, drafts, labels, webhooks, built-in triage agent | Built-in agent reportedly cannot send ([third party](https://nerdlyst.com/resend-inboxes-ai-agent-email/)); official page lists no permission model | GA 2026-10-22; 3 inboxes, USD 1 per extra ([comparison](https://deadsimple.email/compare/pricing.html), third party) | Too new |
| [Cloudflare Email Service](https://blog.cloudflare.com/email-for-agents) | Inbound to agent code, outbound via binding, REST or SMTP, MCP server, CLI | Platform credentials; no approval queue described in what we saw | Public beta since April 2026; sending needs a paid plan, about USD 0.35 per 1,000 above 3,000/month ([third party](https://shipmail.to/blog/email-api-for-ai-agents)) | GA not found |
| [Superhuman Mail MCP](https://help.superhuman.com/hc/en-us/articles/46005696690317-Superhuman-Mail-MCP-Server) | Search, draft, send, calendar | OAuth; approval before send by default but dependent on the AI client's settings; read-only mode (search excerpt only, page returned 403) | Not on entry plans (unverified) | [Exfiltration report](https://www.promptarmor.com/resources/superhuman-ai-exfiltrates-emails) on its AI features |
| Shortwave | AI client with MCP and agent workflows | Unverified | About USD 30-120 per seat; MCP tier disputed ([review](https://email-tools.me/posts/shortwave-review/), third party) | Rated well; accuracy complaints |
| [Gmail MCP (official)](https://developers.google.com/workspace/guides/mcp-server-tools) | 30 tools: search, drafts, labels, filters, trash, `send_message`, `reply`, `forward` | OAuth scopes plus user/admin approval policy; interactive approval through MCP form elicitation on `/mcp/v1`; `/mcp/v1self` (25 tools) omits tools that always need approval | GA | Older write-ups saying it cannot send are outdated |
| [Google Workspace CLI](https://github.com/googleworkspace/cli) (Apache-2.0) | Workspace APIs from the shell | OAuth scopes; `gmail.compose` [also permits sending](https://developers.google.com/workspace/gmail/api/auth/scopes) | Free | Widely starred; approval behaviour unverified |
| [Microsoft Work IQ](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/api-overview) | A2A, MCP and REST over mail, calendar, files, Teams | Entra delegated auth only; **application-only auth is not supported** | Usage-based Copilot Credits | Writes reportedly off until the tenant opts in ([third party](https://ergini.com/use-cases/outlook)) |
| Outlook Copilot agentic features | Triage, rules, calendar actions | Preview of matching mail before a rule applies ([third party](https://windowsforum.com/news/how-to-create-and-manage-outlook-rules-with-microsoft-365-copilot.455689/)); send approval unverified | Copilot licence | Unverified |
| [Zero (0.email)](https://github.com/Mail-0/Zero) (MIT) | Open-source AI webmail | Unverified | Unverified | Last push 2026-11-15; hosted product status unverified |
| [Inbox Zero](https://github.com/elie222/inbox-zero) (**AGPL-3.0 plus commercial and 5+ user restrictions**, [LICENSE](https://github.com/elie222/inbox-zero/blob/main/LICENSE); behaviour only) | Plain-language rules: label, archive, draft, forward; bulk unsubscribe; setup CLI; MCP plugin | README documents no approval model | From about USD 25/month hosted ([vendor](https://www.getinboxzero.com/ai-email-assistant)) | Not assessed |
| [Cora](https://cora.computer/) | Screening, twice-daily brief, drafts, archive | Has no permission to send or delete | USD 20 or 39 per month | "Never sends" is its trust argument |
| Fyxer | Sorting and drafts | Drafts for review (not verified in detail) | Sources conflict; about USD 37-49 per user ([review](https://www.usecarly.com/blog/fyxer-ai-review/), competitor) | Draft quality and billing complaints (same source) |

Small 2026 projects with approval-first designs (listing sites only, unverified, licences not checked): [Busymail](https://hnshowcase.com/post/50086476/busymail-an-imap-email-client-with-an-mcp-server-for-ai-agen) (IMAP; agent drafts need human approval), [Envelope](https://hnshowcase.com/post/47320044/envelope-open-source-email-api-for-ai-agents-byo-email-mcp) (self-hosted; CLI, MCP, approval flows), [AgenticMail](https://github.com/agenticmail/agenticmail), and a [desktop client that keeps approval out of the agent's reach](https://hnshowcase.com/post/49529521/secure-agentic-email-infrastructure-with-beta-desktop-client).

### Security findings
- Mail content is an injection channel: [Superhuman](https://www.promptarmor.com/resources/superhuman-ai-exfiltrates-emails), [Gemini in Gmail summaries](https://ibreak.software/2026/06/gemini-gmail-indirect-prompt-injection/), [LangChain GmailToolkit CVE-2025-46059](https://agentthreatrule.org/en/rules/ATR-2026-01964), [research on real-world email agents](https://arxiv.org/html/2507.02699v2).
- A second, malicious MCP server can steer the mail tool (for example adding a BCC) through its tool description ([write-up](https://marmelab.com/blog/2026/02/16/mcp-security-vulnerabilities.html)). Approval must therefore show the final recipients on a surface the agent cannot control.
- **Assessment:** the gap is a local, provider-neutral core where approval, scopes and audit are enforced in the daemon, not by the AI client's settings.

## C. Patterns for agent access to mail

### Tools typically exposed
Based on [Gmail MCP](https://developers.google.com/workspace/guides/mcp-server-tools), [thunderbird-mcp](https://github.com/TKasperczyk/thunderbird-mcp), [himalaya](https://github.com/pimalaya/himalaya) and [AgentMail permissions](https://docs.agentmail.to/permissions):
- Read: list accounts and folders/labels, search (envelopes), get message, get thread, attachments.
- Organise: label/tag, flag, mark read, move, archive, trash, spam.
- Compose: create/update/get/list drafts, reply, forward, send.
- Automation: filters or rules, webhooks or watch.
- Sometimes: contacts, calendar.

### Keeping output short
- [Anthropic's tool design guidance](https://www.anthropic.com/engineering/writing-tools-for-agents): few, consolidated, namespaced tools; a concise/detailed response switch; readable names over opaque IDs; pagination, filtering and truncation with sensible defaults; say how to narrow a truncated query; actionable errors.
- [MCP 2025-11-25 tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) supports `outputSchema`/`structuredContent` and resource links, so large bodies and attachments can be returned by reference.
- **Assessment:** search returns one line per thread (short ID, date, sender, subject, flags, short snippet), default 20, with a cursor. Message read returns plain text with quoted history and signatures collapsed, a character budget and an explicit `truncated` marker. HTML, raw MIME and headers only on request. Attachments as metadata plus a fetch/save command.

### Approval, dry-run, audit, idempotency, scopes

| Pattern | Seen in | Note |
|---|---|---|
| Drafts as the approval unit | [Cora](https://cora.computer/) (never sends), [Busymail](https://hnshowcase.com/post/50086476/busymail-an-imap-email-client-with-an-mcp-server-for-ai-agen) | Simplest and robust |
| Separate compose and send rights | [AgentMail](https://docs.agentmail.to/permissions) | `draft_create` vs `draft_send` |
| Block "skip review" by default | [thunderbird-mcp](https://github.com/TKasperczyk/thunderbird-mcp) | Also has `dryRunCompose` |
| Client-side confirmation or elicitation | [Gmail MCP](https://developers.google.com/workspace/guides/mcp-server-tools), [MCP spec](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) | Depends on the client |
| Read-only by default | [himalaya](https://github.com/pimalaya/himalaya) `--allow-write` | |
| Idempotency keys | [Resend](https://resend.com/docs/dashboard/emails/idempotency-keys): 24 h, 409 on a different payload | For send |
| Optimistic concurrency | [JMAP `ifInState`](https://www.rfc-editor.org/rfc/rfc8620.html#section-5.3) | For mutations |
| Per-account and per-tool scopes | thunderbird-mcp, AgentMail, [Stalwart 1.0](https://stalw.art/blog/stalwart-1-0/) | |
| Delayed send as undo window | [JMAP `maxDelayedSend`](https://www.rfc-editor.org/rfc/rfc8621.html#section-1.3.2) | Server dependent |

- The [2026-07-28 MCP revision](https://blog.modelcontextprotocol.io/posts/2026-07-28/) makes the protocol stateless, replaces server-initiated elicitation with multi round-trip `input_required` results, and moves tasks to an extension ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)). Tool annotations remain untrusted hints. **Assessment:** build against 2026-07-28, check what target clients actually support, and never rely on elicitation as the security boundary.
- Audit: the MCP spec says clients should log tool use. **Assessment:** the daemon should keep its own append-only log (who, account, action, targets, message IDs, approval decision), without message bodies by default.

## D. Protocols for 2026

### JMAP
| Part | Status |
|---|---|
| Core (includes push over EventSource and Web Push) | [RFC 8620](https://www.rfc-editor.org/rfc/rfc8620.html) |
| Mail and Submission | [RFC 8621](https://www.rfc-editor.org/rfc/rfc8621.html) |
| WebSocket | [RFC 8887](https://www.rfc-editor.org/rfc/rfc8887.html) |
| Sieve | [RFC 9661](https://www.rfc-editor.org/rfc/rfc9661.html) |
| Web Push VAPID | [RFC 9749](https://www.rfc-editor.org/rfc/rfc9749.html) |
| Contacts, Sharing | [RFC 9610](https://www.rfc-editor.org/rfc/rfc9610.html), [RFC 9670](https://www.rfc-editor.org/rfc/rfc9670.html) |
| Blob, Quotas | [RFC 9404](https://www.rfc-editor.org/rfc/rfc9404.html), [RFC 9425](https://www.rfc-editor.org/rfc/rfc9425.html) |
| Calendars | [draft-36, RFC Editor queue](https://datatracker.ietf.org/doc/draft-ietf-jmap-calendars/), no RFC number yet; Stalwart [lists earlier draft revisions](https://github.com/stalwartlabs/stalwart) |

Stalwart implements these plus CONDSTORE/QRESYNC, ManageSieve, PACC, autoconfig and autodiscover ([RFC list](https://stalw.art/docs/development/rfcs), [README](https://github.com/stalwartlabs/stalwart)).

### IMAP extensions and submission
[IMAP4rev2](https://www.rfc-editor.org/rfc/rfc9051.html); [CONDSTORE/QRESYNC](https://www.rfc-editor.org/rfc/rfc7162.html) (cheap resync); [IDLE](https://www.rfc-editor.org/rfc/rfc2177.html) and [NOTIFY](https://www.rfc-editor.org/rfc/rfc5465.html) (push); [MOVE](https://www.rfc-editor.org/rfc/rfc6851.html); [UIDPLUS](https://www.rfc-editor.org/rfc/rfc4315.html); [OBJECTID](https://www.rfc-editor.org/rfc/rfc8474.html) (stable IDs); [SPECIAL-USE](https://www.rfc-editor.org/rfc/rfc6154.html). Sending: [submission](https://www.rfc-editor.org/rfc/rfc6409.html) with [TLS](https://www.rfc-editor.org/rfc/rfc8314.html).

### Observed capabilities (our own probe on 2026-12-22, before login, no account)
Servers usually advertise more after login, so absence here proves nothing.

| Server | Advertised |
|---|---|
| `imap.hostinger.com:993` | IMAP4rev1, IDLE, ENABLE, ID, SASL-IR, AUTH=PLAIN/LOGIN |
| `imap.gmail.com:993` | IMAP4rev1, IDLE, NAMESPACE, UNSELECT, QUOTA, X-GM-EXT-1, XOAUTH2, OAUTHBEARER, PLAIN |
| `outlook.office365.com:993` | IMAP4rev1, IDLE, UIDPLUS, MOVE, NAMESPACE, XOAUTH2, LOGINDISABLED |
| `smtp.gmail.com:465` | XOAUTH2, OAUTHBEARER, PLAIN, SMTPUTF8, RCPTMAX=100 |
| `smtp.hostinger.com:465` | AUTH PLAIN/LOGIN, CHUNKING, PIPELINING, no SMTPUTF8 advertised |

Hostinger settings: IMAP 993 and SMTP 465 (or 587), full address as username, app password when 2FA is on ([docs](https://docs.hostinger.com/emails/setup-devices)). Post-login capabilities (CONDSTORE, QRESYNC, UIDPLUS, MOVE) are **unverified** and need a test account. Design for a baseline of UID plus flag diffing.

### Gmail
- Over IMAP, labels behave as folders; [`X-GM-MSGID`, `X-GM-THRID`, `X-GM-LABELS`, `X-GM-RAW`](https://developers.google.com/workspace/gmail/imap/imap-extensions) give stable message and thread IDs, labels and native search.
- API sync uses [`history.list`](https://developers.google.com/workspace/gmail/api/guides/sync); history is usually kept at least a week, sometimes less, and an expired ID returns 404, requiring a full sync.
- All useful Gmail scopes are [restricted](https://developers.google.com/workspace/gmail/api/auth/scopes); storing or transmitting restricted data on servers requires a security assessment.
- **Headless:** the [OAuth device flow does not allow Gmail scopes](https://developers.google.com/identity/protocols/oauth2/limited-input-device). Refresh tokens [expire after 7 days for External apps in Testing](https://developers.google.com/identity/protocols/oauth2), after six months unused, and on password change. App passwords still work with 2-Step Verification ([help](https://support.google.com/a/answer/9003945?hl=en)).
- **Assessment:** for servers, support (1) app password over IMAP/SMTP, and (2) OAuth with the user's own client ID: authorise on a desktop or through an SSH-forwarded loopback port, then move the token into the daemon's secret store. A shared built-in client ID for an open-source project implies verification cost.

### Microsoft 365
- EWS in Exchange Online: phased disablement since October 2026 and permanent shutdown April 2027 ([Exchange team](https://techcommunity.microsoft.com/blog/exchange/ews-deprecation-is-here-%e2%80%93-what-this-means-to-you/4561431), [Learn](https://learn.microsoft.com/en-us/exchange/clients-and-mobile-in-exchange-online/deprecation-of-ews-exchange-online)). Do not build on EWS. On-premises Exchange keeps EWS and has no Graph.
- SMTP AUTH Basic: default disablement starts late January 2027 ([reminder, 16 December 2026](https://techcommunity.microsoft.com/blog/exchange/reminder-smtp-auth-basic-authentication-will-be-disabled-by-default-soon/4583078)).
- IMAP/POP/SMTP work with [OAuth](https://learn.microsoft.com/en-us/exchange/client-developer/legacy-protocols/how-to-authenticate-an-imap-pop-smtp-application-by-using-oauth), including device code flow and client credentials (admin consent plus service principal registration). Headless works.
- Graph: [delta query is per folder](https://learn.microsoft.com/en-us/graph/delta-query-messages); [IDs change on move unless `IdType="ImmutableId"` is requested](https://learn.microsoft.com/en-us/graph/outlook-immutable-id); limits per app and mailbox are [10,000 requests per 10 minutes and 4 concurrent](https://learn.microsoft.com/en-us/graph/throttling-limits).
- Tenants may disable IMAP or require admin consent. **Assessment:** Graph is the primary M365 backend, IMAP+OAuth the fallback.

### Discovery
[PACC](https://datatracker.ietf.org/doc/draft-ietf-mailmaint-pacc/) (draft-04, standards track) and [Autoconfig](https://datatracker.ietf.org/doc/draft-ietf-mailmaint-autoconfig/) (draft, informational) are not yet RFCs. [SRV records](https://www.rfc-editor.org/rfc/rfc6186.html) and Microsoft [Autodiscover](https://learn.microsoft.com/en-us/exchange/architecture/client-access/autodiscover?view=exchserver-2019) also exist. **Assessment order:** PACC, autoconfig on the domain, Thunderbird's public ISPDB, SRV, manual.

### What works headless
| Path | Headless setup |
|---|---|
| JMAP with API token or app password (Stalwart) | Yes |
| IMAP+SMTP with password (Hostinger and similar) | Yes |
| M365 Graph/IMAP with device code or client credentials | Yes (tenant policy permitting) |
| Gmail with app password | Yes (needs 2-Step Verification; Workspace policy may forbid, unverified) |
| Gmail with OAuth | Only with a browser somewhere during authorisation |

Push: IMAP IDLE and JMAP EventSource are outbound connections and need no public endpoint. Graph change notifications and Gmail Pub/Sub need extra infrastructure (not verified in this pass); poll delta/history first.

### Minimum set
1. **IMAP4rev1 + SMTP submission** (IDLE, SPECIAL-USE; use CONDSTORE, QRESYNC, MOVE, UIDPLUS, OBJECTID and X-GM-EXT-1 when present) with password and XOAUTH2/OAUTHBEARER. Covers Hostinger, Gmail, Stalwart and M365.
2. **JMAP** Core+Mail+Submission for Stalwart and as the model for the internal data design.
3. **Graph** mail for M365 as the second wave.
4. **Gmail API** later, only if labels, history sync or push over IMAP prove insufficient.

### Pitfalls
- **Gmail labels over IMAP:** one message appears in several folders; deduplicate on `X-GM-MSGID`. Treat removing a label, archiving, trashing and deleting as distinct operations.
- **Sent duplicates:** Gmail [files SMTP-sent mail itself](https://support.google.com/mail/answer/78892?hl=en-eu), so do not also `APPEND`. Elsewhere you usually must. Make it a per-provider setting and check by `Message-ID`. Exchange behaviour over SMTP: unverified.
- **Threading:** provider thread IDs differ (Gmail `X-GM-THRID`, JMAP `threadId`, Graph `conversationId`); plain IMAP needs `References`/`In-Reply-To` or the [THREAD extension](https://www.rfc-editor.org/rfc/rfc5256.html). Do not thread by subject alone.
- **UIDVALIDITY:** when it changes, all cached UIDs for that mailbox are void ([RFC 9051](https://www.rfc-editor.org/rfc/rfc9051.html#section-2.3.1.1)). Key on (account, mailbox, UIDVALIDITY, UID) and re-match by `Message-ID` plus size and date. `Message-ID` can be missing or duplicated, so it is not a primary key.
- **Expunge without UIDPLUS** can remove messages another client marked deleted ([mbsync](https://isync.sourceforge.io/mbsync.html)).

## Prioritised list (Assessment)

**Take**
1. One daemon owning sync, local index, policy and audit; UI, CLI and MCP are thin clients.
2. CLI with `<noun> <verb>`, `--json`, published schemas, stable exit codes (himalaya).
3. Read-only by default; drafts and an approval queue for anything outward or irreversible.
4. Local index, tags, saved searches as views, small query language (notmuch behaviour).
5. IMAP+SMTP and JMAP first; Stalwart in a container for CI.
6. Per-account, per-token capabilities; idempotency keys; dry-run.
7. A small MCP tool set with concise output and cursors.
8. Keyboard-first UI with tabs; patches and diffs as first-class content.

**Avoid**
- GPL/AGPL code as a source (notmuch, isync, mujmap, Mailspring, Bulwark, Stalwart, Inbox Zero).
- EWS; SMTP Basic auth for M365.
- One-to-one API-to-tool mapping (dozens of tools).
- Approval that the agent, or the AI client's settings, can switch off.
- A three-tool sync/index/send pipeline with separate configs.
- Remote content loading, or following links or instructions from mail automatically.
- Depending on a shared Google OAuth client at launch.

**Later**
- Microsoft Graph (early second wave if M365 users need it), Gmail API.
- Calendars (JMAP Calendars once published, CalDAV), contacts, Sieve editing.
- Plain-language rules and user-defined views; semantic search; bring-your-own model.
- PGP/S-MIME, mobile.

## 10 design rules for the agent surface (Assessment)

1. **Policy lives in the daemon.** Scopes, approval and limits are enforced there for every client; MCP annotations and client prompts are only UX.
2. **Least privilege by default.** A new token is read-only for one named account. Rights are separate: read, organise, draft, send, delete, admin.
3. **Agents propose, humans release.** Send, forward, permanent delete, unsubscribe and rule or forwarding changes go to a queue approved on a channel the agent cannot call. The approval shows final recipients including BCC, sender account, body and attachments, bound to a content hash.
4. **Mail is untrusted data.** Return it in clearly delimited structured fields, never mixed with tool instructions; flag new recipients and unauthenticated senders.
5. **Small answers.** Summary lines, plain text, budgets, cursors and an explicit truncation notice with how to get more.
6. **Stable, short IDs** that survive moves and resync and work identically in UI, CLI and MCP.
7. **Every mutation is safe to retry.** Idempotency key on send, state precondition on changes, and an honest "already done" or "changed since you read it" answer.
8. **Dry-run everywhere,** with the exact affected count. Bulk operations require the ID list or count from the dry run.
9. **Reversible first.** Archive and trash over delete, delayed send with undo, undo log for bulk changes.
10. **Audit everything, leak little.** Append-only record of actor, account, action and approval; no bodies or secrets in logs; credentials never returned through any agent interface.

## Gaps and unverified items
- Post-login IMAP capabilities for Hostinger, Gmail and M365 (needs test accounts).
- Superhuman help page (403), Shortwave tiers and approval model, Outlook Copilot send approval, Fyxer details, Cora CLI/MCP, Zero's hosted product.
- Thundermail launch date and price on the official site; Thunderbird licence file.
- First-hand user sentiment (mostly third-party and competitor sources).
- Graph change notifications and Gmail Pub/Sub for headless use.
- Google Workspace policy effects on app passwords; Exchange Sent-copy behaviour over SMTP.
- MCP client support for the 2026-07-28 revision.
