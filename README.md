# blood-mail

An AI-native mail client written in [Blood](https://github.com/anomalyco/blood): a desktop app, a headless
daemon, a command line and an MCP server on top of one core. *blood-mail* is a working title.

> [!WARNING]
> This is an early experiment. Blood is pre-alpha, and its TLS and cryptography have had no independent
> audit. Do not connect an account you care about.

Nothing is built yet beyond research and prototypes:

| Path | What it is |
|---|---|
| [docs/research](docs/research) | Protocols, provider sign-in, safe HTML mail and prompt injection, with sources |
| [spikes/tls](spikes/tls) | Does Blood's own TLS reject bad certificates and talk to real mail servers? |

## License

[MIT](LICENSE)
