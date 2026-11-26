#!/bin/bash
# EVE-NG: hide node templates that have no image installed (the greyed-out entries).
# Reversible: files are MOVED to templates-hidden, never deleted.
#
#   hide-unused-templates.sh            dry run: shows what would be kept / hidden
#   hide-unused-templates.sh --apply    hide templates without images
#   hide-unused-templates.sh --restore  bring every hidden template back
#
# Rule (same one EVE uses to grey a node out):
#   qemu      keep if a folder  addons/qemu/<template>-*  exists
#   dynamips  keep if a file    addons/dynamips/<template>-*.image  exists
#   iol       keep if any       addons/iol/bin/*.bin  exists
#   docker    keep if a docker image exists
#   anything else (vpcs, etc.) is always kept
#
# Re-run with --apply after an EVE update or after installing new images
# (a new image folder makes its template show again only after --restore, then --apply).

TPL=${TPL:-/opt/unetlab/html/templates}
HID=${HID:-/opt/unetlab/html/templates-hidden}
ADD=${ADD:-/opt/unetlab/addons}
mode=${1:-dry}

if [ "$mode" = "--restore" ]; then
  for d in intel amd; do
    mkdir -p "$TPL/$d"
    for f in "$HID/$d"/*.yml; do [ -f "$f" ] && mv -n "$f" "$TPL/$d/"; done
  done
  echo "restored all hidden templates"
  exit 0
fi

keep=0; hide=0
for d in intel amd; do
  mkdir -p "$HID/$d"
  for y in "$TPL/$d"/*.yml; do
    [ -f "$y" ] || continue
    b=$(basename "$y" .yml)
    t=$(grep -m1 '^type:' "$y" | awk '{print $2}')
    case "$t" in
      qemu)     n=$(ls -d "$ADD"/qemu/${b}-* 2>/dev/null | wc -l) ;;
      dynamips) n=$(ls "$ADD"/dynamips/${b}-*.image 2>/dev/null | wc -l) ;;
      iol)      n=$(ls "$ADD"/iol/bin/*.bin 2>/dev/null | wc -l) ;;
      docker)   n=$(docker -H=tcp://127.0.0.1:4243 images 2>/dev/null | tail -n +2 | wc -l) ;;
      *)        n=1 ;;
    esac
    if [ "$n" -gt 0 ]; then
      keep=$((keep+1)); [ "$mode" = "dry" ] && echo "KEEP  $d/$b ($t)"
    else
      hide=$((hide+1))
      if [ "$mode" = "--apply" ]; then mv -n "$y" "$HID/$d/"; else echo "HIDE  $d/$b ($t)"; fi
    fi
  done
done
echo "keep: $keep   hide: $hide   (mode: $mode)"
