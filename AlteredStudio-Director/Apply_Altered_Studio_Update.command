#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
source_dir="$PWD"
target=$(/usr/bin/osascript -e 'POSIX path of (choose folder with prompt "Select your working Altered Studio 2 folder")')
target="$(cd "$target" && pwd -P)"
if [[ "$target" == "$source_dir" || ! -f "$target/studio.py" || ! -f "$target/storyboard.py" || ! -f "$target/studio.html" ]]; then
  echo "Choose your existing Altered Studio folder, separate from this extracted update."
  exit 1
fi
if /usr/bin/curl -fsS --max-time 1 http://127.0.0.1:8192/studio/list >/dev/null 2>&1; then
  echo "Close the Altered Studio launcher window before applying the update."
  exit 1
fi
items=(app.py studio.py storyboard.py studio_models.py studio.html director.py director.html
       voice_synth.py dialogue.py video.py detail.py quality_review.py install_weights.py install_optional.sh
       Launch.command Install_Higher_Precision.command Install_Detail_Model.command Install_Voices.command
       PROGRESS.md READ_FIRST.md CREATOR_RESEARCH.md)
for file in "${items[@]}"; do
  [[ -f "$source_dir/$file" ]] || { echo "Update file missing: $file"; exit 1; }
done
[[ -d "$source_dir/director-sample" ]] || { echo "Example images missing."; exit 1; }
backup="$(mktemp -d "$target/update-backup.XXXXXX")"
stage="$(mktemp -d "$target/.update-stage.XXXXXX")"
trap 'rm -rf "$stage"' EXIT
for file in "${items[@]}"; do
  if [[ -f "$target/$file" ]]; then cp -p "$target/$file" "$backup/$file"; fi
  cp -p "$source_dir/$file" "$stage/$file"
done
if [[ -d "$target/director-sample" ]]; then cp -pR "$target/director-sample" "$backup/"; fi
cp -pR "$source_dir/director-sample" "$stage/"
mkdir -p "$backup/project-records"
if [[ -d "$target/studio-data/projects" ]]; then
  cp -pR "$target/studio-data/projects" "$backup/project-records/"
fi
if [[ -f "$target/studio-data/characters.json" ]]; then
  cp -p "$target/studio-data/characters.json" "$backup/project-records/"
fi
changed=()
rollback() {
  local file
  for file in "${changed[@]}"; do
    if [[ -f "$backup/$file" ]]; then cp -p "$backup/$file" "$target/$file"
    else rm -f "$target/$file"
    fi
  done
  echo "Update interrupted. App backups are in $backup."
}
trap 'rollback' ERR
for file in "${items[@]}"; do
  mv -f "$stage/$file" "$target/$file"
  changed+=("$file")
done
mkdir -p "$target/director-sample"
cp -p "$stage"/director-sample/*.jpg "$target/director-sample/"
trap - ERR
echo "Altered Studio Director installed. App and project-record backups are in $backup."
echo "Open Launch.command from your existing folder."
