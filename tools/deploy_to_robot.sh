#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "Usage: $0 <robot-ip-or-hostname> [ros2-overlay-setup.bash]" >&2
  exit 2
fi

ROBOT_HOST="$1"
if [[ ! "$ROBOT_HOST" =~ ^[A-Za-z0-9._:-]+$ ]]; then
  echo "Invalid robot host" >&2
  exit 2
fi

TARGET="unitree@${ROBOT_HOST}"
REMOTE_DIR=/home/unitree/GO2_Mini
DEFAULT_ROS_SETUP=/home/unitree/unitree_ros2/cyclonedds_ws/install/setup.bash
ROS_SETUP="${2:-${GO2_MINI_ROS2_SETUP:-$DEFAULT_ROS_SETUP}}"
if [[ "$ROS_SETUP" != /* || "$ROS_SETUP" =~ [^A-Za-z0-9_./-] ]]; then
  echo "ROS overlay path must be an absolute path without shell metacharacters" >&2
  exit 2
fi

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICE_TMP="$(mktemp)"
trap 'rm -f "$SERVICE_TMP"' EXIT
sed "s|^Environment=GO2_MINI_ROS2_SETUP=.*$|Environment=GO2_MINI_ROS2_SETUP=${ROS_SETUP}|" \
  "$PROJECT_ROOT/go2-mini-foxy.service" > "$SERVICE_TMP"

echo "目标：${TARGET}:${REMOTE_DIR}"
echo "ROS 2 overlay：${ROS_SETUP}"
echo "请先确认机器狗空闲，且没有导航、遥控或动作任务。"
read -r -p '确认空闲后输入 YES 继续：' confirmation
if [[ "$confirmation" != YES ]]; then
  echo "已取消。"
  exit 1
fi

ssh "$TARGET" "test -r /opt/ros/foxy/setup.bash && test -r '$ROS_SETUP'"
ssh "$TARGET" "bash -lc 'source /opt/ros/foxy/setup.bash && source $ROS_SETUP && python3 -c \"from unitree_api.msg import Request\"'"
ssh "$TARGET" "mkdir -p '${REMOTE_DIR}/sounds' '${REMOTE_DIR}/sounds_edge'"

scp \
  "$PROJECT_ROOT/mini_console.py" \
  "$PROJECT_ROOT/README.md" \
  "$PROJECT_ROOT/go2-ap-hotspot.service" \
  "$PROJECT_ROOT/go2-ap-hotspot.sh" \
  "$TARGET:$REMOTE_DIR/"
scp "$SERVICE_TMP" "$TARGET:$REMOTE_DIR/go2-mini-foxy.service"
scp "$PROJECT_ROOT"/sounds/phrase_*.wav "$TARGET:$REMOTE_DIR/sounds/"
scp "$PROJECT_ROOT"/sounds_edge/phrase_*.wav "$TARGET:$REMOTE_DIR/sounds_edge/"

ssh -t "$TARGET" "sudo install -m 644 '${REMOTE_DIR}/go2-mini-foxy.service' /etc/systemd/system/go2-mini-foxy.service && sudo install -m 644 '${REMOTE_DIR}/go2-ap-hotspot.service' /etc/systemd/system/go2-ap-hotspot.service && sudo systemctl daemon-reload && sudo systemctl enable go2-mini-foxy.service && sudo systemctl restart go2-mini-foxy.service && if sudo test -r /etc/go2-ap.env; then sudo systemctl enable --now go2-ap-hotspot.service; else echo 'AP 密钥未配置，已跳过 AP 启动；按 docs/deployment.md 配置 /etc/go2-ap.env'; fi && systemctl is-active go2-mini-foxy.service"

ssh "$TARGET" 'i=0; while [ "$i" -lt 20 ]; do if curl -fsS http://127.0.0.1:8000/api/sounds >/dev/null 2>&1; then echo "GO2 Mini HTTP API is responding on port 8000."; exit 0; fi; i=$((i+1)); sleep 0.5; done; echo "GO2 Mini did not become ready on port 8000." >&2; exit 1'
ssh "$TARGET" 'curl -fsS -X POST -H "Content-Type: application/json" --data "{\"level\":10}" http://127.0.0.1:8000/api/volume'
echo "狗端扬声器音量已设为最大（10/10）。"
