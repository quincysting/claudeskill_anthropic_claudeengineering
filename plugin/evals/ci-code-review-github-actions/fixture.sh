#!/usr/bin/env bash
# The prompt says "our repo", so the run starts in a small git project with a GitHub remote
# instead of an empty folder. Runs only with claude plugin eval --scaffold.
set -euo pipefail
git init -q
printf '# shop-api\n\nOrder service for the web shop.\n' > README.md
printf '{\n  "name": "shop-api",\n  "scripts": { "test": "node --test" }\n}\n' > package.json
git add README.md package.json
git -c user.name=fixture -c user.email=fixture@example.com commit -q -m "Initial commit"
git remote add origin https://github.com/example/shop-api.git
