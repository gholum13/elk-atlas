#!/bin/sh
# ADF&G Harvest Lookup & Data Download (public form): one CSV per species and regulatory year. Usage: ak_harv_dl.sh C 2025
set -e
D=/home/claude/data/ak/harv; mkdir -p $D; cd $D
U=https://secure.wildlife.alaska.gov/DWC/HarvestInformation/HarvestLookup/
curl -s -m 60 -c cj.txt -b cj.txt -o lk.html $U
tok=$(python3 -c "import re;print(re.findall(r'name=\"__RequestVerificationToken\"[^>]*value=\"([^\"]+)\"',open('lk.html',errors='ignore').read())[0])")
n=$( [ "$1" = M ] && echo moose || echo caribou )
for t in 1 2 3; do
  curl -s -m 900 -c cj.txt -b cj.txt -o $n$2.csv --data-urlencode "__RequestVerificationToken=$tok" --data "RegYear=$2&Species=$1&Action=Excel&downloadToken=$t$2" $U && [ -s $n$2.csv ] && break
  sleep 10
done
wc -l $n$2.csv
