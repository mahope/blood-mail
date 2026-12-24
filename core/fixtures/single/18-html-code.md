# Fejl i script

- **From:** Bjørn Dahl <bjorn@example.com>
- **To:** Ann Lund <ann@example.test>
- **Date:** 2026-12-22 10:05 +0100

Kør dette:

````
if [ -f a.txt ]; then
    echo "```" # tre ticks
fi
````

og se efter `exit 1` eller ``a`b``.
