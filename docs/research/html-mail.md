# Rendering HTML mail safely

Research date: 2026-12-22. Question: how to display untrusted HTML mail when the application's language or UI toolkit has no browser engine of its own.

Markers: statements with a link come from that source. **[Assessment]** is our own judgement. **[Unconfirmed]** means not verified against a primary source.

## 1. How existing clients do it

| Client | Engine | Evidence |
|---|---|---|
| Apple Mail | WebKit | [TidBITS](https://tidbits.com/2023/03/13/quirky-tidbits-issue-printing-problem-solved/) (mentions printing only) |
| Mimestream | WebKit; has remote-image and tracker blocking | [Mimestream help](https://mimestream.com/help/user-guide/viewing-settings), [third-party analysis](https://www.gblock.app/articles/is-mimestream-tracking-your-email-block-2026). JavaScript settings **[Unconfirmed]** |
| Thunderbird | Gecko; scripts off in mail, remote content blocked by default, optional "Simple HTML" sanitised view | [developer post, 2014](https://lists.w3.org/Archives/Public/public-htmail/2014Nov/0004.html), [enterprise preferences](https://enterprise.thunderbird.net/manage-updates-policies-and-customization/thunderbird-preferences-enterprise) |
| Outlook classic (Windows) | Microsoft Word engine | [Mailjet](https://documentation.mailjet.com/hc/en-us/articles/38816577432475-Outlook-rendering-issues) |
| New Outlook | WebView2 | same source |
| Mailspring | Electron: sanitiser plus sandboxed iframe without scripts | [Sonar](https://www.sonarsource.com/blog/reply-to-calc-the-attack-chain-to-compromise-mailspring/) |
| Spark | Electron/Chromium on some platforms **[Unconfirmed, competitor's table]** | [source](https://p.codekk.com/detail/rust/flectar/mail) |

**[Assessment]** All clients we found evidence for reuse a browser (or word processor) engine. None writes its own HTML layout engine for mail.

The Mailspring case is the key lesson: the message view was sandboxed, but reply/forward re-rendered the same content outside the sandbox, a sanitiser bypass (mutation XSS) got through, and weak Electron settings turned it into code execution ([Sonar](https://www.sonarsource.com/blog/reply-to-calc-the-attack-chain-to-compromise-mailspring/)). **Every path that renders message HTML (view, quote, reply, forward, print, preview, search snippet) needs the same isolation.**

## 2. WebView2 as an embedded view (Windows)

### 2.1 What can be locked down

| Concern | Mechanism |
|---|---|
| JavaScript | `IsScriptEnabled = FALSE`. Affects document scripts only; host `ExecuteScript` still runs ([settings](https://learn.microsoft.com/en-us/microsoft-edge/webview2/reference/win32/icorewebview2settings)) |
| Host bridge | `IsWebMessageEnabled = FALSE`, `AreHostObjectsAllowed = FALSE`, `AreDefaultScriptDialogsEnabled = FALSE` ([security guidance](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/security)) |
| Dev tools, context menu | `AreDevToolsEnabled`, `AreDefaultContextMenusEnabled` = FALSE ([settings](https://learn.microsoft.com/en-us/microsoft-edge/webview2/reference/win32/icorewebview2settings)) |
| Network | `WebResourceRequested` with filter `*`, all contexts and all request source kinds; answer everything yourself ([how-to](https://learn.microsoft.com/en-us/microsoft-edge/webview2/how-to/webresourcerequested), [source kinds](https://learn.microsoft.com/en-us/microsoft-edge/webview2/reference/win32/icorewebview2_22)). It does **not** fire for virtual host mappings |
| Navigation | Cancel in `NavigationStarting` and `FrameNavigationStarting` ([security guidance](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/security)); handle `NewWindowRequested`; block external URI schemes (`LaunchingExternalUriScheme`) |
| Downloads | Cancel in `DownloadStarting`; deny everything in `PermissionRequested` ([API overview](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/overview-features-apis)) |
| Persistence | InPrivate controller option and a dedicated user data folder ([process model](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/process-model)) |
| Privilege | Run the host non-elevated; WebView2 cannot run as the system user ([security guidance](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/security)) |

**Can everything be blocked "completely"?** Not proven by the documentation. **[Assessment]** Settings plus request interception cover what a script-free document loads through the normal network stack. We found no statement that DNS prefetch, preconnect or speculative loading are intercepted **[Unconfirmed]**. Use layers:

1. sanitise before loading (no `<link>`, `<meta>`, `<base>`, forms, frames, objects, or remote URLs),
2. a CSP injected by the host: `default-src 'none'; img-src mailres:; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'`,
3. request interception with deny by default,
4. a browser argument that points DNS and proxy to nowhere (works in our [prototype](../../spikes/html)),
5. verify with a packet capture, not with API events.

Local files and UNC paths: load the document as a string or through your own scheme (never `file://`), strip `file:` and `\\host\share` references in the sanitiser, and cancel such navigations. Whether WebView2 can otherwise touch a UNC path from string-loaded content gave no signal in our [prototype](../../spikes/html), with or without protection.

### 2.2 Memory, composition, runtime

- **Processes:** one browser process per user data folder, plus renderer, GPU and utility processes; share one environment and one folder ([process model](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/process-model)). `MemoryUsageTargetLevel = Low` or `TrySuspend` for hidden views ([property](https://learn.microsoft.com/en-us/dotnet/api/microsoft.web.webview2.core.corewebview2.memoryusagetargetlevel?view=webview2-dotnet-1.0.2792.45), [performance](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/performance)). No official memory figure was found. **[Assessment]** Expect a multi-process cost in the order of a browser tab or more; measure in a prototype, and reuse one view instead of one per message.
- **Visual hosting:** `ICoreWebView2CompositionController.RootVisualTarget` accepts an `IDCompositionVisual` or `Windows.UI.Composition.ContainerVisual`; the app positions it, sizes it through `Bounds`, commits, and must forward mouse and pointer input and set the cursor itself ([reference](https://learn.microsoft.com/en-us/microsoft-edge/webview2/reference/win32/icorewebview2compositioncontroller)). **[Assessment]** So yes, it can be composed and animated (transform, opacity, clip on the parent visual); smooth resize animation and accessibility/IME behaviour need a prototype.
- **Runtime:** the Evergreen runtime ships with Windows 11 and is present on most Windows 10 machines; a bootstrapper of about 2 MB installs it; a fixed version adds more than 250 MB. A long-running app keeps the old runtime until the environment is recreated, so handle `NewBrowserVersionAvailable` ([distribution](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution)).

## 3. WKWebView and WebKitGTK

**WKWebView (macOS):** set [`allowsContentJavaScript`](https://developer.apple.com/documentation/webkit/wkwebpagepreferences/allowscontentjavascript) to false; add a [`WKContentRuleList`](https://developer.apple.com/documentation/webkit/wkcontentrulelist) that blocks all URLs; decide navigation in the navigation delegate; use a non-persistent data store; serve inline images through a custom scheme handler. The Apple pages fetched had no body text, so API details rest on general knowledge **[Unconfirmed]**.

**WebKitGTK (Linux):** `enable-javascript` = false and `enable-javascript-markup` = false (removes script elements and attributes while parsing), `enable-dns-prefetching` = false, keep `allow-file-access-from-file-urls` and `allow-universal-access-from-file-urls` off ([WebKitSettings](https://webkitgtk.org/reference/webkit2gtk/stable/class.Settings.html)); handle policy decisions and use an ephemeral session.

**[Assessment]** Three engines behind one "safe HTML view" interface; the sanitiser, URL policy and image fetcher should be shared code so behaviour does not differ per platform.

## 4. Alternative: own sanitiser and limited renderer

- [ammonia](https://docs.rs/ammonia/latest/ammonia/struct.Builder.html) (Rust): allowlist; by default no `style` attribute or element, but URL schemes include `ftp`, `ssh`, `xmpp` and more, so the list must be narrowed. `filter_style_properties` covers inline styles only, not stylesheets.
- [DOMPurify](https://github.com/cure53/DOMPurify/wiki/Security-Goals-&-Threat-Model) (JS): states it is not a CSS sanitiser and does not reliably stop external requests; output is only safe in the context it was sanitised for.
- CSS needs a real CSS parser with a property and value allowlist. Never filter with regular expressions.
- Sanitisers as configured by default miss CSS-only exfiltration ([Styled to Steal, CCS 2025](https://misc0110.net/files/stylemail_ccs25.pdf)).
- Recent example: a Roundcube sanitiser bypass through SVG `animate` with a namespaced attribute, exploited in the wild (CVE-2025-68461, [analysis](https://blog.ostorlab.co/cve-2025-68461-xss-roundcube.html), [KEV summary](https://kev.5sn.com/2025/CVE-2025-68461)).

### What mail actually uses

- Support varies widely: on [caniemail's scoreboard](https://www.caniemail.com/scoreboard/) Apple Mail (macOS) supports 288/308 tested features, Gmail webmail 154/308, Outlook.com 173/308, Outlook for Windows 59/307. This measures client support, not how often senders use a feature.
- A vendor study of 5,000 marketing mails (2026) reportedly found table layout in about 99.5%, media queries in 97.5% and dark mode handling in 14% ([Email Love](https://emaillove.com/html-email-builder)). **[Unconfirmed]**: figures seen only through a search summary, not in the page itself.
- We found no reliable figure for inline CSS or `<style>` usage.

**[Assessment]** A limited renderer must at least handle nested tables with widths, padding and backgrounds, inline CSS and `<style>` with media queries, and images. That is a small layout engine, with a long tail of broken mail. It gives a tiny attack surface and no network stack, but low fidelity. Sensible split: **native renderer for text and simple person-to-person mail, sandboxed system web view for the rest**, with a plain-text toggle always available. A native renderer written in a memory-unsafe language would move the risk rather than remove it.

## 5. Known attacks

| Attack | What happens | Countermeasure |
|---|---|---|
| Tracking pixels | Open time, IP, client leaked | Block remote content by default; proxy |
| Scriptless CSS fingerprinting | Container queries, `calc` and selectors fingerprint client/OS; 8 of 21 mail apps susceptible ([Cascading Spy Sheets](https://securityboulevard.com/2026/01/ndss-2025-exploiting-the-complexity-of-modern-css-for-email-and-browser-fingerprinting/)) | No conditional remote loads; proxy fetches all referenced resources |
| CSS exfiltration | Attacker styling applied to secret (e.g. decrypted) text recovers it ([Styled to Steal](https://dl.acm.org/doi/pdf/10.1145/3719027.3765189)) | Never put attacker markup and secret text in one document; no remote fonts |
| EFAIL | Tampered encrypted mail or HTML wrapping sends plaintext to the attacker ([efail.de](https://efail.de/)) | Require authenticated encryption/integrity; decrypt parts in isolation; no remote loads for decrypted mail |
| SVG | Scriptable and animatable format; sanitiser bypasses | No inline SVG; SVG attachments never rendered in the app context |
| `cid:` | Inline parts; also used to learn or abuse local paths (see Mailspring) | Resolve only within the same message, through an internal scheme with random IDs; image types only |
| `data:` URIs | Hides HTML/SVG; size abuse | Images only (PNG, JPEG, GIF, WebP), size cap; never for navigation |
| UNC / `file:` (Windows) | SMB authentication leaks NTLM hashes; Outlook CVE-2023-23397 and CVE-2024-21413 ([Check Point](https://research.checkpoint.com/2024/the-risks-of-the-monikerlink-bug-in-microsoft-outlook-and-the-big-picture/)) | Allowlist `https`, `http`, `mailto` only; never pass other links to the shell; also check calendar/reminder properties |
| Remote fonts, prefetch, DNS | Leak without any visible image | Strip `@font-face`, `@import`, `<link>`; disable prefetch; CSP |
| `meta refresh`, `base` | Silent navigation, rewritten URLs | Remove |
| Forms | Credential phishing, data submission | Remove `form`/`input`; `form-action 'none'` |
| Link spoofing | Visible text differs from target; homographs | Show the real target; punycode for mixed-script hosts; warn on mismatch |
| Dangerous attachments | Executables, scripts, containers | Use Outlook's [blocked list](https://support.microsoft.com/en-us/office/blocked-attachments-in-outlook-434752e1-02d3-4e90-9124-8b81e49a8519) as a baseline; set Mark-of-the-Web / quarantine attribute **[Assessment]** |

## 6. Image proxies

- **Apple** (Mail Privacy Protection): downloads remote content in the background on arrival, not on open, and hides the IP address ([support](https://support.apple.com/guide/mail/protect-email-privacy-mlhlp1205/mac)).
- **Gmail:** shows images by default; senders cannot learn the device or location or set cookies; Google scans images ([help](https://support.google.com/mail/answer/145919)). Fetching through Google's proxy is widely documented elsewhere; the help page does not use the word.
- **HEY:** own proxy, fetches only URLs referenced in viewed mail, no referrer, image content types only, SVG rejected ([HEY image proxy](https://www.hey.com/image-proxy/)).

**[Assessment]** A desktop client without a proxy cannot hide the user's IP. With the optional self-hosted server, that server can proxy, but its IP then identifies a single user. Prefetching on arrival hides open time but confirms delivery to the sender and downloads attacker content, including for spam; make it opt-in and never for junk.

## 7. Policy

### Blocked by default (no user setting)

1. JavaScript, plugins, frames, objects, applets, `meta`, `base`, `link`.
2. Forms and form controls.
3. Inline and external SVG, MathML.
4. `@import`, `@font-face`, remote fonts, remote stylesheets.
5. All URL schemes except `https`, `http`, `mailto` for links and internal `cid` / capped image `data:` for images.
6. `file:`, UNC paths, custom protocol handlers.
7. In-view navigation, new windows, downloads, permission requests.
8. Cookies, storage, referrer, persistent cache.
9. CSS positioning that escapes the message area (`position: fixed`) **[Assessment]**.

### Blocked by default, user can allow (per message or per trusted, DKIM-aligned sender)

10. Remote images, fetched by the app (not by the view): no cookies, no referrer, generic user agent, size and type checks, redirects limited, private and link-local addresses refused (SSRF, relevant on the server).
11. Opening a dangerous attachment type (warning plus save only; executables never opened from the app).

Never allow remote content for junk, failed authentication, or decrypted mail.

### Allowed

12. Tables, common text and layout tags, sanitised inline CSS and `<style>` (property allowlist, no `url()` except internal), media queries, `cid:` images.
13. Links, opened in the system browser after showing the real destination; known tracking parameters optionally removed.
14. Plain-text view for every message.

## 8. Tests worth automating

A hostile-mail corpus rendered in each engine while capturing DNS and TCP on the machine: zero packets on open. Cases: every URL-bearing attribute and CSS property, `srcset`, `picture`, `video poster`, `@font-face`, `dns-prefetch`, `meta refresh`, UNC, SVG `animate`, mutation XSS samples, and the same corpus through quote, reply, forward and print.

## 9. Gaps

- WebView2 was tested in a [prototype](../../spikes/html), but without a packet capture, and `dns-prefetch` and
  `preconnect` gave no signal even unprotected, so nothing is proven for them.
- No official memory numbers for WebView2; our own are in the prototype.
- The CCS 2025 paper was only read through search excerpts.
- Current Spark and new-Outlook isolation details are undocumented in what we found.
- Frequency of CSS features in real mail is poorly documented.
