# Sign-in with Google and Microsoft for an installed mail client

Research date: 2026-12-22. Context: an open source (MIT) desktop and headless-server mail client that is not (yet) verified with either provider.

Markers: statements with a link come from that source. **[Assessment]** is our own judgement. **[Unconfirmed]** means we could not verify it against a primary source.

## 1. Google

### 1.1 Scopes

| Access path | Scope | Category |
|---|---|---|
| IMAP + SMTP with XOAUTH2 | `https://mail.google.com/` | restricted |
| Gmail API, read and change | `gmail.modify` | restricted |
| Gmail API, send only | `gmail.send` | sensitive |
| Gmail API, filters and settings | `gmail.settings.basic` | restricted |

Categories: [Gmail API scopes](https://developers.google.com/workspace/gmail/api/auth/scopes). IMAP, POP and SMTP require `https://mail.google.com/`: [XOAUTH2 protocol](https://developers.google.com/workspace/gmail/imap/xoauth2-protocol). The scope page says `mail.google.com` should only be requested when the app must permanently delete mail.

**[Assessment]** Both paths land in "restricted", so choosing the Gmail API over IMAP does not reduce the verification burden. `gmail.modify` is also believed to cover sending, which would make `gmail.send` redundant **[Unconfirmed]**.

### 1.2 Verification, CASA and the personal-use exception

Verification is not required for ([restricted scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification), [when verification is not needed](https://support.google.com/cloud/answer/13464323)):

- personal use (the developer alone, or a few people known personally), with a user cap and an "unverified app" warning
- internal use (Google Workspace / Cloud Identity organisation, project owned by it, user type Internal): no warning and no 100-user cap
- development and testing

CASA (a security assessment by an independent assessor) is required when restricted-scope data can be accessed from or through a third-party server, and must be repeated at least every 12 months ([source](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)). The review takes "several weeks"; Google's page states no price. Third-party sources quote roughly USD 500-4,500 per year for the lower tiers and 6-12 weeks end to end **[Unconfirmed]** ([Stingrai](https://www.stingrai.io/blog/google-casa-assessment-2026), [Startup Fortune](https://startupfortune.com/how-to-pass-google-oauth-restricted-scope-verification-before-launch-day/)).

### 1.3 Publishing status and user type

Source: [Manage app audience](https://support.google.com/cloud/answer/15549945).

- **Testing:** only listed test users (max 100). Authorisations and refresh tokens expire **7 days** after consent for anything beyond basic profile scopes. Unusable for a mail client in daily use.
- **In production, unverified:** any Google account can authorise, but users see the warning screen, and there is a cap of 100 new users **over the lifetime of the project** that cannot be reset ([unverified apps](https://support.google.com/cloud/answer/7454865)). The 7-day expiry is documented only for Testing ([OAuth 2.0 overview](https://developers.google.com/identity/protocols/oauth2)); **[Assessment]** tokens in production therefore follow the normal rules in 1.6.
- **Personal:** a user type limited to the single account that created the project; it cannot be changed later. It avoids the warning screen but does not fit anyone with more than one Google account.
- **Internal:** only accounts in the owning organisation.

A Workspace administrator can independently restrict or block third-party apps from Gmail scopes, which can also revoke existing tokens ([app access control](https://knowledge.workspace.google.com/admin/apps/control-which-apps-access-google-workspace-data)).

### 1.4 OAuth flow

- Desktop: loopback redirect `http://127.0.0.1:<random port>` with PKCE (S256). Custom URI schemes are discouraged/unsupported and the copy/paste (OOB) flow has been removed. A desktop app's `client_secret` cannot be kept confidential ([OAuth for desktop apps](https://developers.google.com/identity/protocols/oauth2/native-app)).
- **Device flow does not allow Gmail scopes.** The allowed list is limited to sign-in, two Drive scopes and two YouTube scopes ([limited-input devices](https://developers.google.com/identity/protocols/oauth2/limited-input-device)).
- **[Assessment]** For a headless server: run the authorisation on a machine with a browser and transfer the token over an encrypted channel, or forward the loopback port over SSH.

### 1.5 App passwords (IMAP/SMTP without OAuth)

- They still exist and require 2-Step Verification. Not available with security-key-only 2SV, Advanced Protection, or (per the consumer help page) some work/school accounts. They are revoked when the account password changes ([Google Account help](https://support.google.com/accounts/answer/185833)).
- Workspace: password-only sign-in over IMAP/SMTP was turned off on 14 March 2025; app passwords are the exception ([transition guide](https://knowledge.workspace.google.com/admin/sync/transition-from-less-secure-apps-to-oauth), [third-party clients](https://knowledge.workspace.google.com/admin/sync/set-up-gmail-with-a-third-party-email-client)). Admins can turn IMAP off per user.
- No end date for app passwords was found **[Unconfirmed]** that none has been announced.

### 1.6 When refresh tokens stop working

From the [OAuth 2.0 overview](https://developers.google.com/identity/protocols/oauth2): the user revokes access; unused for 6 months; the password changes and the token holds Gmail scopes; more than 100 live refresh tokens per account per client (the oldest is silently invalidated); time-limited access expires; an admin restricts the services; a Google Cloud session control policy applies; 7 days in Testing status.

### 1.7 Policy that applies to AI features

Gmail data from restricted scopes falls under [Limited Use](https://developers.google.com/terms/api-services-user-data-policy) and the [Workspace API user data policy](https://developers.google.com/workspace/workspace-api-user-data-developer-policy): data may only serve prominent user-facing features, and may not be used to create, train or improve AI/ML models except a model personalised for that specific user. Email clients, including generative AI summaries, are listed as appropriate app types.

**[Assessment]** Sending mail content to a third-party LLM API is a transfer. It needs to serve a user-facing feature with consent, the provider must not train on it, and for a verified app it very likely counts as access "through a third-party server", which triggers CASA.

## 2. Microsoft

### 2.1 App registration

- Registration requires a Microsoft Entra tenant ([quickstart](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-register-app)). Account types: single tenant, multiple tenants, multiple tenants plus personal accounts, or personal only.
- A personal Microsoft account without a directory can no longer register apps; getting a directory usually means signing up for Azure, which asks for a payment card **[Unconfirmed, community sources]** ([Q&A](https://learn.microsoft.com/en-us/answers/questions/6042112/no-path-for-a-solo-developer-to-get-an-entra-clien)).
- Public client: loopback redirect where the port is ignored for `localhost`; `http://127.0.0.1` must be added through the app manifest; IPv6 loopback is not supported ([redirect URIs](https://learn.microsoft.com/en-us/entra/identity-platform/reply-url)). Use PKCE and no secret.
- Device code flow works with `/common`, `/consumers` and `/organizations`, including personal accounts ([device code](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code)). Microsoft recommends organisations block it as far as possible with Conditional Access ([policy](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-block-authentication-flows)).

### 2.2 Scopes

- IMAP/SMTP: `https://outlook.office.com/IMAP.AccessAsUser.All`, `https://outlook.office.com/SMTP.Send`, plus `offline_access`; SASL XOAUTH2; works for Microsoft 365 and Outlook.com ([source](https://learn.microsoft.com/en-us/exchange/client-developer/legacy-protocols/how-to-authenticate-an-imap-pop-smtp-application-by-using-oauth)).
- Graph: `Mail.ReadWrite`, `Mail.Send`, `offline_access` ([permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference)).

### 2.3 Consent: the most important finding for work accounts

The Microsoft-managed default consent policy (also the default for new tenants) lets users consent to delegated permissions **except** a list that includes Graph `Mail.Read`, `Mail.ReadWrite`, `Mail.ReadBasic`, `MailboxSettings.*` and calendar/contact scopes, and Exchange Online `IMAP.AccessAsUser.All`, `POP.AccessAsUser.All`, `EWS.AccessAsUser.All`, `EAS.AccessAsUser.All` ([manage app consent policies](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/manage-app-consent-policies)). `Mail.Send` and `SMTP.Send` are not on the list.

A separate **mail client policy**, enabled by default, lets users self-consent for Apple Mail, Spark, eM Client, Samsung Email, Android Mail and **Thunderbird** ([same page](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/manage-app-consent-policies)).

Timeline: the change for Exchange protocols rolled out October-November 2025 ([MC1163922](https://mc.merill.net/message/MC1163922)) and was extended to more Graph permissions in June-July 2026 ([MC1304287](https://msmessagecenter.com/MC1304287/)). Existing consents keep working; tenants with custom policies are unchanged.

Consequences:

- **Yes, a tenant can block a custom app while Thunderbird works.** With default settings, a new app cannot get mail read access without an administrator, over either IMAP or Graph. An admin must grant consent (or set up an admin consent request workflow, [docs](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/configure-user-consent)).
- **[Assessment]** Publisher verification does not get around this, because the exclusion is per permission and the mail client list is curated by Microsoft.
- Personal Outlook.com accounts have no tenant administrator; the user consents.

[Publisher verification](https://learn.microsoft.com/en-us/entra/identity-platform/publisher-verification-overview) is free, but requires a verified Microsoft AI Cloud Partner Program account, an app registered with a work or school account, and a publisher domain. Users may be unable to consent to unverified multitenant apps when risk-based step-up consent is on.

### 2.4 Basic authentication, SMTP AUTH, EWS

- Basic auth for IMAP, POP, EWS and more is disabled in all Exchange Online tenants and cannot be re-enabled ([source](https://learn.microsoft.com/en-us/exchange/clients-and-mobile-in-exchange-online/deprecation-of-basic-authentication-exchange-online)).
- Basic auth for SMTP AUTH: the [16 December 2026 reminder](https://techcommunity.microsoft.com/blog/exchange/reminder-smtp-auth-basic-authentication-will-be-disabled-by-default-soon/4583078) says gradual enforcement starts towards the end of January 2027, with self-service exemptions (max 50 mailboxes) until 31 March 2027. This supersedes the "end of December 2026" date in the [January 2026 timeline](https://techcommunity.microsoft.com/blog/exchange/updated-exchange-online-smtp-auth-basic-authentication-deprecation-timeline/4489835). Irrelevant for a client that uses OAuth.
- SMTP AUTH itself (also with OAuth) can be disabled per organisation or mailbox, and is disabled when security defaults are on ([docs](https://learn.microsoft.com/en-us/exchange/clients-and-mobile-in-exchange-online/authenticated-client-smtp-submission)). **A client must be able to handle IMAP working while SMTP does not.**
- Outlook.com requires OAuth2, and IMAP/POP access is off by default ([support page](https://support.microsoft.com/en-us/office/pop-imap-and-smtp-settings-for-outlook-com-d088b986-291d-42b8-9564-9c414e2aa040)).
- EWS: phased disablement in Exchange Online since 1 October 2026, permanently off on 1 April 2027 ([EWS deprecation](https://learn.microsoft.com/en-us/exchange/clients-and-mobile-in-exchange-online/deprecation-of-ews-exchange-online), [announcement summary](https://tenantwizards.com/announcements/exchange-online-ews-permanent-shutdown-april-2027)). Do not build on EWS.

### 2.5 Graph or IMAP

**[Assessment]**

| | IMAP + SMTP | Graph |
|---|---|---|
| Code reuse across providers | high | Microsoft only |
| Can be disabled separately by tenant/mailbox | yes (IMAP, SMTP AUTH) | less commonly |
| Admin consent under default policy | needed to read | needed to read |
| Delta sync, categories, rules, focused inbox | limited | native |

Start with IMAP/SMTP behind a provider abstraction and add a Graph backend when SMTP AUTH restrictions or product needs require it.

### 2.6 Token lifetime

Refresh tokens last 90 days for public clients (12-24 hours for some federation types and email one-time passcode), are replaced on every use (store the new one), and can be revoked at any time by password change, the user or an admin ([refresh tokens](https://learn.microsoft.com/en-us/entra/identity-platform/refresh-tokens)). **[Assessment]** A client that syncs regularly stays signed in indefinitely unless Conditional Access (sign-in frequency, device compliance, location, device code block) forces a new sign-in.

## 3. Client IDs in open source clients

### 3.1 What projects do

- **Ship their own ID in the source.** Thunderbird's public source contains a Google client ID and secret and a Microsoft client ID, with the comment "Don't copy these values for your own application - register one for yourself!" ([OAuth2Providers.sys.mjs](https://raw.githubusercontent.com/mozilla/releases-comm-central/master/mailnews/base/src/OAuth2Providers.sys.mjs)).
- **Bring your own client.** Command line tools such as Himalaya and mutt setups have each user register an app ([Himalaya guide](https://lobstermail.ai/blog/himalaya-oauth2-how-to-set-up-gmail-and-outlook-email-auth-from-the-cli), [mutt guide](https://hackmd.io/@linD026/mutt-oauth2)) (third-party sources).
- **Inject at build time.** Official builds get the project's ID from CI secrets; forks supply their own. **[Assessment]** This keeps the ID out of the repository, but it can still be extracted from the binary.

### 3.2 Terms

- Google [API Terms of Service](https://developers.google.com/terms): keep credentials confidential, prevent other API clients from using them, and "Developer credentials may not be embedded in open source projects". The terms name client IDs as developer credentials. They also forbid misrepresenting your API client's identity.
- Google's [OAuth best practices](https://developers.google.com/identity/protocols/oauth2/resources/best-practices): do not commit client credentials to a code repository or publish them. At the same time, the [desktop app docs](https://developers.google.com/identity/protocols/oauth2/native-app) acknowledge installed apps cannot keep a secret. So the secret is not a security boundary, but publishing it is still against the stated terms.
- Microsoft [identity platform terms](https://learn.microsoft.com/en-us/legal/microsoft-identity-platform/terms-of-use): Access Credentials ("keys, secrets, tokens, and other credentials") are non-transferable and must be kept confidential and not shared; all activity under them is the owner's responsibility. **[Assessment]** A public client has no secret, and publishing the application ID is common practice; the terms do not clearly say whether the ID alone is an "Access Credential".

### 3.3 Reusing Thunderbird's client ID

**Not permitted or defensible, and this project should not do it.** The ID is assigned to Mozilla's app; the source asks others not to copy it; Microsoft's terms make credentials non-transferable; Google's terms forbid misrepresenting your client's identity and using credentials this way. Practically, the consent screen would say "Thunderbird", the owner can rotate or lose the ID at any time, and the mail client consent exemption was given to Thunderbird, not to this app.

### 3.4 What open distribution requires

**Google, one shared project-owned client offered to the public:**

- brand verification, public homepage and privacy policy on a verified domain ([unverified apps](https://support.google.com/cloud/answer/7454865))
- restricted scope verification with in-app disclosure and a Limited Use statement
- annual CASA if data passes through a third-party server (including a hosted relay or, **[Assessment]**, a cloud LLM)
- without verification: hard lifetime cap of 100 users

Whether a purely local client is exempt from CASA is disputed: Google's page ties it to server access, but some projects report being asked anyway **[Unconfirmed]** ([issue](https://github.com/MehdiMamas/keytray/issues/26), [issue](https://github.com/unicornops/zmail/issues/268)).

**Google, bring your own client:** each user creates a project, publishes it "In production" (not Testing) and clicks through the warning under the personal-use exception. No verification needed by the project.

**Microsoft:** one multitenant + personal accounts registration owned by the project, ideally publisher verified. Organisation users will still need admin consent for mail read access under default settings; let them supply their own client ID and tenant.

## 4. Conclusion

### 4.1 Recommended sign-in for private use now

| Account type | Recommendation | Fallback |
|---|---|---|
| Gmail (consumer) | Own Google Cloud project per user, External + In production (unverified), desktop client, loopback + PKCE, scope `https://mail.google.com/` | App password with 2SV |
| Workspace, own organisation | Internal user type, same flow | App password if the admin allows it |
| Workspace, someone else's organisation | Ask the admin to trust the client ID | App password if allowed |
| Outlook.com / Hotmail | Own Entra registration (multitenant + personal), auth code + PKCE; device code for headless | none (OAuth required) |
| Microsoft 365, own tenant | Same registration, admin consent once | none |
| Microsoft 365, someone else's tenant | Request admin consent for the app; verify SMTP AUTH is enabled | Use an allowed client (e.g. Thunderbird) for that account, or forwarding if policy permits |

Design consequences **[Assessment]**: client ID, secret and tenant must be configurable; do not commit Google credentials to the repository; store tokens in the OS keychain (encrypted file on headless servers); treat "needs re-authentication" as a normal state; report IMAP and SMTP capability separately.

### 4.2 If it becomes a product

| Item | Time | Money |
|---|---|---|
| Google brand + restricted scope verification | weeks | no Google fee stated |
| CASA (if server or cloud AI involved), yearly | about 6-12 weeks first time **[Unconfirmed]** | about USD 500-4,500/year **[Unconfirmed]** |
| Domain, homepage, privacy policy, demo | days of work | domain cost |
| Microsoft publisher verification | days, if the partner account exists | free |
| Getting onto Microsoft's mail client exemption list | no documented application process **[Unconfirmed]** | - |

## 5. Gaps

- Exact `adminConsentRequired` values in the Graph permissions reference were not read (very long page); the consent policy page was used instead.
- Whether a local-only client with a cloud LLM needs CASA: must be asked of Google.
- Whether Google enforces the "no credentials in open source" clause against mail clients.
- Whether tokens in "In production, unverified" status have any extra expiry: not stated anywhere we read.
