#!/bin/sh
set -eu
mkdir -p /work/artifacts/checks /work/output
cp /solution/reference.py /work/artifacts/checks/audit.py
cd /work
python artifacts/checks/audit.py --bundle /bundle --out artifacts/checks/audit.json
python /solution/answer.py /bundle /work
