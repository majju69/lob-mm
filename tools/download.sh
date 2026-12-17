#!/usr/bin/env bash
set -euo pipefail
URL="https://emi.nasdaq.com/ITCH/Nasdaq%20BX%20ITCH/20191230.BX_ITCH_50.gz"
OUT="data/20191230.BX_ITCH_50.gz"
SIZE=$(curl -sI "$URL" | tr -d '\r' | awk 'tolower($1) == "content-length:" {print $2}')
N=16
CHUNK=$(( (SIZE + N - 1) / N ))
mkdir -p data/parts
for i in $(seq 0 $((N - 1))); do
    a=$(( i * CHUNK ))
    b=$(( a + CHUNK - 1 ))
    if [ "$b" -ge "$SIZE" ]; then b=$(( SIZE - 1 )); fi
    curl -s --retry 5 -r "$a-$b" -o "data/parts/$(printf %02d "$i")" "$URL" &
done
wait
cat data/parts/* > "$OUT"
rm -r data/parts
if [ "$(stat -f%z "$OUT")" -ne "$SIZE" ]; then echo "size mismatch: run the script again"; exit 1; fi
gzip -t "$OUT"
echo "downloaded $OUT ($SIZE bytes), gzip check OK"
