# Where this comes from

`bloodpdf` is a PDF library by farookmohammed, under the [MIT license](LICENSE). It is a copy of
<https://github.com/farookmohammed/blood-pdf> at commit `19fb48503faaff025f59db1d1fb2d2418a0d8139` (version 0.1.0, 26 December 2026).
The tables in `src/data` have licenses of their own: see [THIRD-PARTY.md](THIRD-PARTY.md).

It is copied and not fetched, so that what we have read is what is built. The files here are unchanged. Left out are its command line,
its tools and its check of PDF/A: `src/pdfa*.blood`, `src/xmp_model.blood` and `src/data/pdfa_fixtures.blood`.

`package.blood` gives it no capabilities: no files, no network, no clock and no foreign functions, and the compiler sees to that. What is
left is that a hostile file can make it stop, go on for long or use much memory. So nothing but the package `pdf` uses it, and the window
runs that in a process of its own. See [ADR 28](../docs/adr/0032-pdf.md).

To take a newer version: read what is different, copy the same files, and write the new commit here.
