#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p data/raw evidence
get() {
  if [ ! -s "$2" ]; then
    curl -A 'Mozilla/5.0' --retry 3 -fLsS "$1" -o "$2.part"
    mv "$2.part" "$2"
  fi
}
get https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page evidence/tlc.html
get https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf evidence/yellow.pdf
for m in 2024-11 2024-12 2025-01 2025-02; do
  name="yellow_tripdata_${m}.parquet"
  get "https://d37ci6vzurychx.cloudfront.net/trip-data/$name" "data/raw/$name"
done
