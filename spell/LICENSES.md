# Where the words come from

`words_da.blood` and `words_en.blood` are made from the two sources below by `scripts/wordlists.py`, which checks the files it
is given by their SHA-256. The words are written in a compact form: sorted, each as the part it shares with the one before and
the rest.

## Danish: Det Centrale Ordregister (COR)

COR level 1, version 1.5.1.0, from Dansk Sprognævn: <https://ordregister.dk/files/cor1.5.1.0.tsv>. Released under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/): the licence line stands with the earlier releases at
<https://ordregister.dk/doc/Gamle-udgaver.html>, and Dansk Sprognævn says that the register is free for everybody and may be
used for any purpose. We take the forms that the register marks as standard (`N`) or as correct but not standardised (`K`).

SHA-256: `1c4d1c06bd676e66be8e8c0af68615c8a892472a05af3b261ba8a9d1f2d2b82b`

## English: SCOWL

SCOWL 2020.12.07 (<http://wordlist.aspell.net/>), lists up to size 60, American and British spelling.

SHA-256: `5587667caa20c4891390c2d42dbb4d5c4c3f41bee77af1457ece3ba23fb859cc`

```
Copyright 2000-2018 by Kevin Atkinson

  Permission to use, copy, modify, distribute and sell these word
  lists, the associated scripts, the output created from the scripts,
  and its documentation for any purpose is hereby granted without fee,
  provided that the above copyright notice appears in all copies and
  that both that copyright notice and this permission notice appear in
  supporting documentation. Kevin Atkinson makes no representations
  about the suitability of this array for any purpose. It is provided
  "as is" without express or implied warranty.
```

SCOWL is made from several lists, and all their notices are in [SCOWL-COPYRIGHT](SCOWL-COPYRIGHT): among them 12Dicts (public domain),
the ENABLE list (public domain), the lists of Moby (public domain), Ispell (BSD), VarCon and WordNet (their own permissive
licences).
