#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <robot-ip-or-hostname>" >&2
  exit 2
fi

ROBOT_HOST="$1"
if [[ ! "$ROBOT_HOST" =~ ^[A-Za-z0-9._:-]+$ ]]; then
  echo "Invalid robot host" >&2
  exit 2
fi

TARGET="unitree@${ROBOT_HOST}"
REMOTE_DIR=/home/unitree/GO2_Mini
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "目标：${TARGET}:${REMOTE_DIR}"
echo "请先确认机器狗空闲，且没有导航、遥控或动作任务。"
read -r -p '确认空闲后输入 YES 继续：' confirmation
if [[ "$confirmation" != YES ]]; then
  echo "已取消。"
  exit 1
fi

ssh "$TARGET" 'test -r /opt/ros/foxy/setup.bash && test -r /home/unitree/unitree_ros2/cyclonedds_ws/install/setup.bash'
ssh "$TARGET" "mkdir -p '${REMOTE_DIR}/sounds'"

scp \
  "$PROJECT_ROOT/mini_console.py" \
  "$PROJECT_ROOT/README.md" \
  "$PROJECT_ROOT/go2-mini-foxy.service" \
  "$PROJECT_ROOT/go2-ap-hotspot.service" \
  "$PROJECT_ROOT/go2-ap-hotspot.sh" \
  "$TARGET:$REMOTE_DIR/"
scp "$PROJECT_ROOT"/sounds/phrase_*.wav "$TARGET:$REMOTE_DIR/sounds/"

ssh -t "$TARGET" "sudo install -m 644 '${REMOTE_DIR}/go2-mini-foxy.service' /etc/systemd/system/go2-mini-foxy.service && sudo install -m 644 '${REMOTE_DIR}/go2-ap-hotspot.service' /etc/systemd/system/go2-ap-hotspot.service && sudo systemctl daemon-reload && sudo systemctl enable go2-mini-foxy.service && sudo systemctl restart go2-mini-foxy.service && if sudo test -r /etc/go2-ap.env; then sudo systemctl enable --now go2-ap-hotspot.service; else echo 'AP 密钥未配置，已跳过 AP 启动；按 docs/deployment.md 配置 /etc/go2-ap.env'; fi && systemctl is-active go2-mini-foxy.service"

ssh "$TARGET" 'curl -fsS http://127.0.0.1:8000/api/sounds >/dev/null && echo "GO2 Mini HTTP API is responding on port 8000."'
