# Third-party notices

Kalka Engine is released under the [MIT License](LICENSE). It uses or contains the following works of others.

## In this repository

### Unicode character data

`engine/unidata.blood` (categories and case maps) and the property tables used for text direction and line breaking come from the
Unicode Character Database.

- Copyright © 1991-2026 Unicode, Inc.
- Unicode License V3, see [licenses/Unicode-3.0.txt](licenses/Unicode-3.0.txt)

### English hyphenation patterns

The patterns in `engine/hyph.blood` are the « hyph-en-us » set of the TeX community.

- Copyright (C) 1990, 2004, 2005 Gerard D.C. Kuiken
- Copying and distribution of these patterns, with or without modification, are permitted in any medium without royalty provided
  the copyright notice and this notice are preserved.

### AVIF decoding

`engine/avif/` follows rav1d 1.1.0, the Rust port of dav1d.

- Copyright © 2018-2019, VideoLAN and dav1d authors
- Copyright © 2023-2024, VideoLAN, dav1d authors, and Internet Security Research Group
- BSD 2-Clause License, see [engine/avif/LICENSE-DAV1D](engine/avif/LICENSE-DAV1D)

## Downloaded when building

Packages of [Blood](https://github.com/anomalyco/blood) 0.0.23: `image`, `brotli`, `html`, and the standard library.

- Copyright (c) 2026 Anomaly
- MIT License, see [licenses/Blood-MIT.txt](licenses/Blood-MIT.txt)

These packages themselves contain:

- the static dictionary of Brotli (RFC 7932), Copyright (c) the Brotli Authors, MIT License, <https://github.com/google/brotli>;
- parts that follow image-rs 0.24.8 (VP8), Copyright (c) PistonDevelopers and image-rs contributors, MIT License or Apache License
  2.0, <https://github.com/image-rs/image>;
- parts of the standard library with their own notices, listed in the
  [notices of Blood](https://github.com/anomalyco/blood/blob/v0.0.23/THIRD-PARTY-NOTICES.md).

## Not included

No font is included. The Web Platform Tests used to measure the engine are not included either.
