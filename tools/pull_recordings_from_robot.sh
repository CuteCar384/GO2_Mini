#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "Usage: $0 <robot-ip-or-hostname> [robot-id]" >&2
  exit 2
fi

ROBOT_HOST="$1"
ROBOT_ID="${2:-${ROBOT_HOST//[^A-Za-z0-9._-]/_}}"
if [[ ! "$ROBOT_HOST" =~ ^[A-Za-z0-9._:-]+$ || ! "$ROBOT_ID" =~ ^[A-Za-z0-9._-]+$ ]]; then
  echo "Invalid robot host or robot ID" >&2
  exit 2
fi

TARGET="unitree@${ROBOT_HOST}"
REMOTE_DIR=/home/unitree/GO2_Mini/recordings
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST_DIR="$PROJECT_ROOT/recordings/$ROBOT_ID"
mkdir -p "$DEST_DIR"

files="$(ssh "$TARGET" "find '$REMOTE_DIR' -maxdepth 1 -type f -name 'recording_*.wav' -printf '%f\\n' 2>/dev/null | sort -V || true)"
if [[ -z "$files" ]]; then
  echo "No saved recordings found on ${TARGET}."
  exit 0
fi

while IFS= read -r filename; do
  [[ "$filename" =~ ^recording_[0-9]+\.wav$ ]] || continue
  temporary="$DEST_DIR/.${filename}.tmp.$$"
  scp "$TARGET:$REMOTE_DIR/$filename" "$temporary"
  if [[ -e "$DEST_DIR/$filename" ]] && ! cmp -s "$temporary" "$DEST_DIR/$filename"; then
    rm -f "$temporary"
    echo "Conflict: $DEST_DIR/$filename already exists with different audio." >&2
    exit 1
  fi
  mv "$temporary" "$DEST_DIR/$filename"
  echo "Collected $ROBOT_ID/$filename"
done <<< "$files"
