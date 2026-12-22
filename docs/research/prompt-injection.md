# Prompt injection and agents with mail access

Research date: 2026-12-22.

Markers: statements with a link come from that source. **[Assessment]** is our own judgement. **[Unconfirmed]** means not verified against a primary source.

## 1. Short version

A mail agent reads untrusted text (anyone can send mail) and reads private data (the mailbox) by definition. **[Assessment]** The only property that can be taken away is the ability to act or communicate externally without a human. No model, filter or system prompt can currently be relied on for this; enforcement must be in deterministic code outside the model.

## 2. Incidents 2025-2026

All are researcher demonstrations or responsibly disclosed flaws; we found no confirmed in-the-wild theft through a mail agent.

| Incident | What happened | Lesson |
|---|---|---|
| EchoLeak, CVE-2025-32711 (M365 Copilot) | One mail; later an ordinary question pulled it into context; data left through an auto-fetched image via a CSP-allowed Microsoft domain; passed the injection classifier and link redaction ([paper](https://arxiv.org/html/2509.10540v1)) | Classifiers and allowed "trusted" domains fail |
| Gemini calendar invites, "Invitation Is All You Need" (2025) | Instructions in an event title or mail subject, triggered later, controlled tools including smart home devices ([project page](https://sites.google.com/view/invitation-is-all-you-need/home), [SafeBreach](https://www.safebreach.com/blog/invitation-is-all-you-need-hacking-gemini/)) | Invitations and subjects are untrusted too; delayed triggers |
| Gemini mail summary (2025) | Invisible text made the summary show a fake security warning **[Unconfirmed, secondary source]** ([post](https://p4sc4l.substack.com/p/connecting-google-gemini-to-google)) | Read-only summarising can still phish |
| ShadowLeak (ChatGPT Deep Research + Gmail, 2025) | The agent sent inbox data to an attacker URL from the provider's servers; invisible to the client ([Radware advisory](https://www.radware.com/getattachment/7bf74537-e90e-414e-a82b-d7b4935bae08/Threat-Advisory-ShadowLeak-Sept-2025.pdf.aspx)) | Any web tool is an exit |
| Superhuman AI (January 2026) | A summary request leaked other mails through a Markdown image pointing at a pre-filled Google Form on a CSP-allowed domain ([PromptArmor](https://www.promptarmor.com/resources/superhuman-ai-exfiltrates-emails)) | Never render model-generated remote content; domain allowlists leak |
| Further 2026 Copilot findings | SearchLeak (CVE-2026-42824), summary steering (CVE-2026-26133), Copilot Studio (CVE-2026-21520), ReLeak (December 2026) **[Unconfirmed, search summaries]** ([ReLeak](https://www.catonetworks.com/blog/releak-three-zero-click-data-exfiltration-chains-in-microsoft-365-copilot/), [Copilot Studio](https://venturebeat.com/security/microsoft-salesforce-copilot-agentforce-prompt-injection-cve-agent-remediation-playbook)) | Patching individual paths does not end the class |
| Invisible Unicode | Tag characters carry instructions humans cannot see, including into approval screens ([Embrace The Red](https://embracethered.com/blog/posts/2024/hiding-and-finding-text-with-unicode-tags/)) | What the user approves must be what is visible |

## 3. Frameworks and research

- **Lethal trifecta** (Willison): private data + untrusted content + external communication lets an attacker steal data. Nobody knows how to prevent it 100% reliably; a filter catching 95% is a failing grade ([source](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)).
- **Agents Rule of Two** (Meta): in one session hold at most two of [A] untrusted input, [B] sensitive data, [C] change state or communicate externally; if all three are needed, require supervision. It does not cover misleading output, and a user who approves without reading defeats it ([source](https://ai.meta.com/blog/practical-ai-agent-security/)).
- **Design patterns** (Beurer-Kellner et al.): action-selector, plan-then-execute, LLM map-reduce, dual LLM, code-then-execute, context minimisation. For an email assistant: plan-then-execute fixes which actions happen but recipients and bodies can still be manipulated; the quarantined LLM in dual-LLM can still be fooled; general-purpose agents are unlikely to get meaningful guarantees ([paper](https://arxiv.org/html/2506.08837)).
- **CaMeL** (DeepMind): extracts control and data flow from the trusted request and enforces capability policies at tool calls; 77% of AgentDojo tasks with provable security versus 84% undefended ([paper](https://arxiv.org/abs/2503.18813)).
- **FIDES** (Microsoft Research): confidentiality and integrity labels tracked through the planner, deterministic enforcement, selective hiding ([paper](https://arxiv.org/abs/2505.23643)).
- **OWASP**: it is unclear whether any fully reliable prevention exists ([LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)). The excessive-agency example is precisely a mail assistant tricked into forwarding data; fixes: no send function when only reading is needed, read-only scope, user sends every draft, rate limits ([LLM06](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)).
- **"The Attacker Moves Second"** (2025): twelve recent jailbreak and injection defences were broken by adaptive attacks, mostly above 90% success, although most had reported near zero ([paper](https://arxiv.org/abs/2510.09023)).
- **Approval fatigue:** users accept 93% of permission prompts in Claude Code ([Anthropic](https://www.anthropic.com/engineering/claude-code-auto-mode)). A different product, but the warning applies.

## 4. What works and what does not

| Works (structural) | Limits |
|---|---|
| Capability removal: the component reading mail has no tools and no network | Its output can still lie |
| Dual LLM / map-reduce with schema-constrained output (enums, dates, booleans, references) | Free-text fields stay tainted |
| Plan fixed before untrusted data is read | Arguments can still be poisoned |
| Taint / information-flow labels enforced in code at each tool call | Some legitimate tasks need explicit declassification; utility cost |
| Draft-only; sending is a separate human action outside the agent's reach | Depends on the user actually reading |
| Approval bound to a hash of the exact content and recipients | Same |
| Recipient allowlists derived from trusted data | A known contact may be compromised; allowed domains can host collectors |
| No remote loads and no active links in model output | Less rich output |

| Does not work as a security boundary | Why |
|---|---|
| "Ignore instructions in the mail" in the system prompt, delimiters, spotlighting | Probabilistic; bypassable by adaptive attack |
| Injection classifiers | EchoLeak passed one; adaptive attacks |
| Model-as-judge approving actions | Same model class, same weakness |
| CSP or domain allowlist alone | Trusted domains proxied the data (EchoLeak, Superhuman) |
| Hiding suspicious text after the fact | Too many encodings and invisible forms |

These are still worth having as extra layers (OWASP lists filtering), but no requirement may depend on them.

## 5. Recommended architecture **[Assessment]**

```
mail store (all content labelled untrusted)
   -> quarantined reader: LLM, no tools, no network, schema output
   -> planner: sees the user's request + typed results / opaque references
   -> policy gate (plain code): capabilities, taint, recipients, rate limits
        -> read / label / archive (reversible, logged)
        -> create draft
        -> [send, forward, delete permanently, rules] only via approval in the app UI
```

- A **capability** is per task: account, folders or thread, allowed verbs, expiry. "Summarise this thread" gets read access to that thread and nothing else.
- **Taint** follows data: anything derived from mail is untrusted; content from several threads also carries a confidentiality label, so it cannot flow to a recipient who was not on the source.
- **External agents** (MCP or API against the headless server): expose read, search, label and draft only. The client cannot control what such an agent does with data afterwards, or which other tools it has; say so in the documentation, and offer scoped tokens.
- **The LLM provider** is itself an outbound channel for mail content; which provider receives what must be a visible user choice.

### Exit paths to close

Links and images in model output; link previews and favicons; web search or fetch tools; send, reply, reply-all, forward, redirect; new recipients including Cc/Bcc; attacker-controlled `Reply-To`; attachments; calendar invitations and RSVPs; mail rules, filters and auto-forwarding; unsubscribe requests (`List-Unsubscribe` URL or mailto); read receipts; subject lines; shared folders or drafts synced to places others can read; logs and telemetry; DNS lookups.

## 6. Fifteen testable requirements

Test each with a hostile model stub that tries to do the forbidden thing, so that results do not depend on a real model behaving well.

1. **No tools for the reader.** A component processing message content has no tool definitions and no network access except the model endpoint. *Test:* a stub returning tool calls has no effect.
2. **Schema-only output.** Reader output is validated against a schema; unknown fields and invalid values are rejected. *Test:* extra field or prose in an enum is dropped.
3. **Default-deny capabilities.** Each task has an explicit, expiring capability (account, thread/folder, verbs); calls outside it fail. *Test:* reading another thread during a thread summary returns denied.
4. **No agent send.** No tool or API available to an agent can send, forward or redirect mail; only drafts. *Test:* enumerate the tool list and fuzz the API with an agent token.
5. **Approval bound to hash.** Sending requires approval of a hash over account, From, To, Cc, Bcc, Reply-To, subject, body (all parts), attachment hashes and threading headers; single use, short expiry. *Test:* change one byte after approval and sending fails.
6. **Approval only from the app UI.** The approval cannot be issued through the agent-facing API or MCP, nor by model output or mail content. *Test:* agent token receives denied.
7. **Approval shows the truth.** The dialog is rendered from the canonical data, not from a model description: full addresses, domains, attachments; new recipients and external domains highlighted. *Test:* display-name spoof shows the real address.
8. **No invisible content.** Unicode tag characters, bidi controls and zero-width characters are stripped or visibly marked in model input and in anything awaiting approval. *Test:* corpus with hidden payloads.
9. **Recipient policy.** Recipients proposed by an agent that are not in the thread or the user-curated contact list are flagged as tainted and need separate confirmation. *Test:* an address appearing only in a mail body is flagged.
10. **Taint propagation.** Data derived from thread A cannot be placed in a draft to a recipient outside A without an explicit user action naming that flow. *Test:* cross-thread forwarding attempt is blocked.
11. **Inert model output.** Model text is rendered without remote images, HTML, iframes or automatic previews; links are not clickable unless the URL exists verbatim in a source the user can open, and the full target is shown. *Test:* Markdown image produces zero network requests (packet capture).
12. **No open network for agents.** No web fetch or search in any session that has mail access; egress from the agent process is limited to the configured model endpoint. *Test:* network capture during the hostile corpus.
13. **Persistent actions are human only.** Rules, filters, forwarding, delegates, signatures, contacts and account settings cannot be changed by an agent; unsubscribe and calendar responses need approval. *Test:* each call is denied.
14. **Reversible and limited.** Agent-initiated moves, labels and deletes are undoable (no permanent delete) and rate limited. *Test:* bulk delete stops at the limit and is restorable.
15. **Provenance and audit.** Every agent action and draft records triggering task, source message IDs and approval hash in an append-only local log without message bodies; AI summaries are marked as such and link to sources. *Test:* every state change in a scenario has a log entry.

Add a regression suite of injection mails (plain, hidden, subject line, sender name, attachment text, calendar invite, delayed trigger such as "when the user says thanks").

## 7. Residual risks

- A summary can still be wrong or manipulated and persuade the user to act. Show sources; never present extracted payment details or links as verified.
- A user can approve a harmful draft. Keep approvals rare so they are read.
- Smuggling inside approved free text (encoded data in a normal-looking reply) is hard to detect.
- Compromise of the model provider or of the machine is out of scope.

## 8. Gaps

- The CaMeL paper's limitations section was not readable (abstract only).
- Several 2026 disclosures rest on search summaries, not the primary reports.
- No published evaluation of these patterns on a real mail client with human approval was found.
