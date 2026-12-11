Q=$1; R=/opt/nhom18/current; echo "release $(cat $R/RELEASE_SHA)"
one() { M=$Q/work; rm -rf $M; cp -a $Q/qa07/matrix $M; D=$M/runs/r1-A-f1
  case $1 in
    nothing) ;; requests-lost) rm $D/raw/requests.csv;; requests-changed) sed -i '2s/,OK,/,ERR,/' $D/raw/requests.csv;;
    counters-changed) echo ' ' >> $(ls $D/raw/run-*/tv3-capture.json);; metrics-lost) rm $D/metrics.json;; job-is-a-list) echo '[]' > $D/job.json;;
    compare-file-lost) rm $M/compare/r1-f1-*.json;; esac
  python3 -u $R/scripts/run-matrix.py --out $M --resume --confirm-apply >$Q/work.log 2>&1 </dev/null; r=$?
  c=$(python3 -c "import json;print(json.load(open('$M/manifest.json'))['complete'])")
  python3 -B $R/analysis/summarize_matrix.py $M --out $Q/work-o >/dev/null 2>&1; s=$?; rm -rf $Q/work-o
  echo "$1: resume exit $r, complete $c, summary exit $s"; grep -a 'KHÔNG ĐẠT:' $Q/work.log | cut -c1-200; }
date -u +%FT%TZ
for d in nothing requests-lost requests-changed counters-changed metrics-lost job-is-a-list compare-file-lost; do one $d; done
rm -rf $Q/work $Q/work.log; date -u +%FT%TZ
