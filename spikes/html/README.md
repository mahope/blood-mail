# HTML mail spike

**Question.** Can Windows' WebView2 show hostile HTML mail with no script execution and no network traffic,
and what does it cost in memory and start-up time?

**Answer (WebView2 runtime 159.0.4402.72, SDK 1.0.4402.50, one Windows 11 laptop, 2026-12-23): yes, with all
five protection layers on.** The 29 hostile mails ran no script, sent no request, looked up no name and
opened no connection. With the lock-down off, 24 of them gave about 95 different signals when opened the same way.
The other five gave none either way, so they prove nothing. This is not a security audit.

**Without the browser arguments** the other four layers still stopped every script and every request, but a frame
had its host name looked up, and three empty connections were opened to the canary server. A name lookup is
enough to track a reader. That is why the arguments are needed, or a sanitiser that removes frames.

| Class | Signals, lock-down off | On |
|---|---|---|
| Images, `srcset`, backgrounds | 8 to 11 | 0 |
| CSS: `@import`, fonts, every kind of `url()` | 10 to 18 | 0 |
| `<link>`: icon, prefetch, preload, modulepreload | 4 | 0 |
| Speculation rules | 2 | 0 |
| `meta refresh`, `base href` | 5 | 0 |
| Frames, objects, embeds | 14 | 0 |
| SVG | 6 | 0 |
| Scripts, `on*` handlers, fetch, beacon, WebSocket, worker | 18 | 0 |
| WebRTC (STUN over UDP, TURN over TCP) | 4 | 0 |
| Forms: automatic, clicked, `formaction` | 3 | 0 |
| Clicks: link, `ping`, new window, `javascript:`, download | 6 | 0 |
| Video, audio, poster | 6 | 0 |
| Windows shares, mail opened from a `file:` address | 8 | not applicable |
| Windows shares, mail opened from memory | 0 | 0 |

A signal is one address in one mail seen in one way: a request to a canary HTTP server on loopback, a STUN
packet, a name the browser asked for, a name in the Windows DNS cache, or a script that left a mark.
The counts with the lock-down off vary a little between runs because some loads are cut short.

**Cost** (10 starts each, median, lowest to highest)

| | New profile folder | Used profile folder |
|---|---|---|
| Process start to first mail painted | 1125 ms (1093 to 1290) | 929 ms (860 to 1040) |
| Next mail in the same view | 185 ms (173 to 211) | 188 ms (173 to 194) |
| Private memory, host and 6 browser processes | 163 MB | 162 MB |
| Of that in RAM (private working set) | 115 MB | 114 MB |

"Painted" is the browser's own first contentful paint. The host itself is under 3 MB of the total.
Other programs were running on the laptop.

**What this means for the design**

- Keep one view and reuse it. Create it in the background, so nobody waits a second for it.
- Show plain text without it. A second of waiting and 160 MB is a lot for "Saturday works".
- Serve the mail from a scheme of our own (`mailview:`) with the policy as a response header. The header is in
  force before the first byte of the mail, and nothing in the mail can come ahead of it.
- `cid:` can be registered as a real scheme, so inline images work without rewriting the mail.
- Keep all five layers, and sanitise first as well, frames above all. The browser arguments help, but Microsoft
  [advises against them in production](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/webview-features-flags)
  because they may change at any time. The runtime updates itself, so run this test against every new version.
- With the browser arguments off, the runtime contacts its own configuration service at start. With them on,
  24 ordinary mails over about 40 seconds caused no traffic at all.

**Limits**

- The mails are not sanitised here, on purpose. A product should do both.
- No packet capture, since that needs administrator rights. The evidence is the canary servers, the browser's
  own network log, the socket tables (polled, so a very short connection could be missed) and the DNS cache.
- The network log shows a UDP `connect` to a fixed Microsoft IPv6 address. It is the browser's check for IPv6. It
  sent no bytes, and connecting a UDP socket sends no packet.
- These gave no signal with the lock-down off either, so nothing is proven about them: `dns-prefetch`,
  `preconnect`, `prerender`, manifest, search and touch-icon links, `attributionsrc`, a reporting address in
  the mail's own policy, SVG `use` from another file, images inside an SVG image, SVG filters from CSS, CSS
  video tracks, `onfocus`, and links that open another program (the click is cancelled).
- Windows shares were never touched by a mail opened from memory, with or without the lock-down. Never load a
  mail from a `file:` address.
- Memory of a view that has shown nothing, and the time for the first mail in a view that is ready, were not measured.
- This is a throwaway host: closing it with a script answer on the way is unsafe, and paths must be plain ASCII.
- Not tested: a policy or registry setting that adds browser arguments, touch, printing, accessibility, IPv6
  networks, long sessions, and memory with very large mails.

**Run.** Needs clang, a Windows SDK and Python 3. Unpack the NuGet package
[Microsoft.Web.WebView2](https://www.nuget.org/packages/Microsoft.Web.WebView2) (it is a zip file) into an empty
folder.

```powershell
.\build.ps1 -Sdk C:\path\to\package -Out C:\path\to\out
python run.py C:\path\to\out dns 140    # next to the test, in an elevated terminal
python run.py C:\path\to\out test       # about 90 seconds; ends with PASS or FAIL
python run.py C:\path\to\out measure
python run.py C:\path\to\out shot
```

A window opens for each run. The test fails if anything gets out, if a mail was not loaded or clicked, or if the
DNS cache was not watched, since Windows shares cannot be seen without it. The run without browser arguments
may show the frame's name lookup and nothing else.

| File | |
|---|---|
| `mailview.h`, `mailview.cpp` | the locked view behind a C interface: 6 functions (and 3 for the test), no callbacks, no structs |
| `host.c` | test window, timing and memory, using only that interface |
| `cases.txt` | the hostile mails |
| `first.html`, `second.html` | ordinary mails for timing and the picture |
| `run.py`, `build.ps1` | canary servers and report; build |

**Licence.** The SDK (headers and the static loader) is under a BSD 3-clause licence, which fits an MIT
project: ship Microsoft's copyright notice and licence text with the program. The SDK is not in this
repository. The runtime is proprietary and part of Windows 11. All names and mails are invented.
