#!/usr/bin/env bash
set -e

source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate call

python src/vapi-mcp.py &
ngrok http 8000 &
python src/realtor-agent.py &

wait
