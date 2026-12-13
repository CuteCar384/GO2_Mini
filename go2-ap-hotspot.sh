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

if ! nmcli -g NAME connection show | grep -Fxq "$SSID"; then
  nmcli connection add type wifi ifname "$IFACE" con-name "$SSID" ssid "$SSID" >/dev/null
fi
nmcli connection modify "$SSID" \
  802-11-wireless.mode ap 802-11-wireless.band a 802-11-wireless.channel 36 \
  802-11-wireless-security.key-mgmt wpa-psk \
  802-11-wireless-security.psk "$PASSWORD" \
  ipv4.method shared ipv6.method ignore \
  connection.autoconnect yes connection.autoconnect-priority 999
nmcli connection up "$SSID" ifname "$IFACE"
echo "Started 5 GHz AP $SSID on $IFACE (channel 36)"
