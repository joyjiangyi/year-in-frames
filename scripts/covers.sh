#!/bin/sh
# Source still, new output directory, portrait and landscape crops in source pixels.
set -eu
[ "$#" -eq 4 ] || { echo 'usage: covers.sh source new-directory W:H:X:Y W:H:X:Y' >&2; exit 2; }
check_crop() {
  printf '%s\n' "$1" | awk -F: -v a="$2" -v b="$3" '
    NR != 1 || NF != 4 {exit 1}
    {for(i=1;i<=4;i++) if($i !~ /^[0-9]+$/) exit 1}
    $1<=0 || $2<=0 || $1*b!=$2*a || $1+$3>w || $2+$4>h {exit 1}
  ' w="$width" h="$height"
}
size=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=s=x:p=0 "$1")
width=${size%x*}
height=${size#*x}
check_crop "$3" 3 4 && check_crop "$4" 16 9 || { echo '裁切框超出原图或比例不符' >&2; exit 2; }
mkdir "$2"
crop() {
  ffmpeg -nostdin -v error -n -noautorotate -i "$1" -vf "format=rgb24,crop=$2" -frames:v 1 "$3"
}
crop "$1" "$3" "$2/cover-3x4.png"
crop "$1" "$4" "$2/cover-16x9.png"
