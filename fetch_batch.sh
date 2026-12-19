#!/bin/bash
# Append batch.tsv rows to photos.tsv and download each photo into photos/.
#
# batch.tsv: tab-separated, no header, one row per delivery:
#   <unique id>  <YYYY-MM-DD local date>  <restaurant name>  <photo url>
# Re-running is safe: ids already in photos.tsv aren't added twice.
set -uo pipefail
cd "$(dirname "$0")"
mkdir -p photos
[ -f photos.tsv ] || printf 'id\tdate\trestaurant\turl\n' > photos.tsv
[ -f batch.tsv ] || { echo "no batch.tsv" >&2; exit 1; }
while IFS=$'\t' read -r id d r u; do
  [ -z "$id" ] && continue
  grep -q "^$id	" photos.tsv || printf '%s\t%s\t%s\t%s\n' "$id" "$d" "$r" "$u" >> photos.tsv
  curl -s -L -o "photos/$d-$id.jpg" -w "$d $r %{http_code} %{size_download}\n" "$u"
done < batch.tsv
rm -f batch.tsv
