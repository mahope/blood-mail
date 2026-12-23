# blood-mail

An AI-native mail client written in [Blood](https://github.com/anomalyco/blood): a desktop app, a headless
daemon, a command line and an MCP server on top of one core. *blood-mail* is a working title.

> [!WARNING]
> This is an early experiment. Blood is pre-alpha, and its TLS and cryptography have had no independent
> audit. Do not connect an account you care about.

Nothing is built yet beyond research and prototypes:

See [SPEC.md](SPEC.md) for the plan.

| Path | What it is |
|---|---|
| [docs/research](docs/research) | Protocols, provider sign-in, safe HTML mail and prompt injection, with sources |
| [spikes/tls](spikes/tls) | Does Blood's own TLS reject bad certificates and talk to real mail servers? |
| [spikes/inbox](spikes/inbox) | A 10,000-message inbox in five visual directions, with speed measurements |
| [spikes/html](spikes/html) | Can Windows' web view show hostile HTML mail without scripts or network traffic? |
| [patches](patches) | Fixes to Blood that are reported upstream but not released yet |

## License

[MIT](LICENSE)
