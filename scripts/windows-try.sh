#!/usr/bin/env bash
set +e
blood test store -k "each part"
blood test daemon; a=$?
blood test terminal; b=$?
exit $((a + b))
