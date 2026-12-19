#!/bin/sh
set -eu
mkdir -p /logs/verifier
echo 0 > /logs/verifier/reward.txt
python /tests/verify.py /bundle /tests/gold.json /work > /logs/verifier/static.json
python -c 'import json;print(json.load(open("/logs/verifier/static.json"))["binary"])' > /logs/verifier/reward.txt
