#!/usr/bin/env bash
set -euo pipefail
IFACE="${GO2_AP_IFACE:-wlan0}"
PASSWORD="${GO2_AP_PASSWORD:?Set GO2_AP_PASSWORD in /etc/go2-ap.env}"

# Keep our selected name stable across boots. On first install, choose the first unused profile.
SSID_FILE=/etc/go2-ap-ssid
if [[ -s "$SSID_FILE" ]]; then
  SSID="$(cat "$SSID_FILE")"
else
  for n in $(seq -w 1 99); do
    SSID="GO2_${n}"
    if ! nmcli -g NAME connection show | grep -Fxq "$SSID"; then break; fi
  done
  printf '%s\n' "$SSID" > "$SSID_FILE"
fi

PROFILE_UUID=""
while IFS= read -r uuid; do
  [[ "$(nmcli -g connection.id connection show uuid "$uuid" 2>/dev/null || true)" == "$SSID" ]] || continue
  [[ "$(nmcli -g connection.type connection show uuid "$uuid" 2>/dev/null || true)" == "802-11-wireless" ]] || continue
  [[ "$(nmcli -g 802-11-wireless.mode connection show uuid "$uuid" 2>/dev/null || true)" == "ap" ]] || continue
  profile_iface="$(nmcli -g connection.interface-name connection show uuid "$uuid" 2>/dev/null || true)"
  [[ -z "$profile_iface" || "$profile_iface" == "$IFACE" ]] || continue
  PROFILE_UUID="$uuid"
  break
done < <(nmcli -g UUID connection show)

if [[ -z "$PROFILE_UUID" ]]; then
  PROFILE_NAME="${SSID}-ap"
  suffix=1
  while nmcli -g NAME connection show | grep -Fxq "$PROFILE_NAME"; do
    PROFILE_NAME="${SSID}-ap-${suffix}"
    suffix=$((suffix + 1))
  done
  nmcli connection add type wifi ifname "$IFACE" con-name "$PROFILE_NAME" ssid "$SSID" >/dev/null
  PROFILE_UUID="$(nmcli -g UUID connection show "$PROFILE_NAME")"
fi

nmcli connection modify uuid "$PROFILE_UUID" \
  802-11-wireless.mode ap 802-11-wireless.band a 802-11-wireless.channel 36 \
  802-11-wireless-security.key-mgmt wpa-psk \
  802-11-wireless-security.psk "$PASSWORD" \
  ipv4.method shared ipv6.method ignore \
  connection.autoconnect yes connection.autoconnect-priority 999
nmcli connection up uuid "$PROFILE_UUID" ifname "$IFACE"
echo "Started 5 GHz AP $SSID on $IFACE (channel 36)"
