#!/usr/bin/env bash
#
# install-skills.sh — set up the agent skills for the oak frame builder.
#
# Installs, into THIS repo (.claude/):
#   plugins  : superpowers, ponytail
#   skills   : doubt-driven-development, constraint-driven-development,
#              source-driven-development   (addyosmani/agent-skills)
#              grill-with-docs, prototype  (mattpocock/skills)
#
# Then backfills addyosmani's repo-level references/ directory, which a
# per-skill install does not copy (their issue #361).
#
# Usage:
#   ./install-skills.sh            # install everything
#   ./install-skills.sh --check    # report what is present, change nothing
#   ./install-skills.sh --global   # install to ~/.claude instead of ./.claude
#
# Deliberately NOT installed: ADHD. It is an ideation tool and the design
# phase is over. Add it back with:
#   npx -y skills@latest add UditAkhourii/adhd --agent claude-code --yes

set -euo pipefail

AGENT="claude-code"
SCOPE_FLAG=""
SCOPE_DESC="this repo (./.claude)"
CHECK_ONLY=0

OSMANI_REPO="addyosmani/agent-skills"
OSMANI_SKILLS=(
  doubt-driven-development
  constraint-driven-development
  source-driven-development
)
POCOCK_REPO="mattpocock/skills"
POCOCK_SKILLS=(
  grill-with-docs
  prototype
)

# --------------------------------------------------------------------------
# output helpers
# --------------------------------------------------------------------------
if [ -t 1 ]; then
  BOLD=$(printf '\033[1m'); DIM=$(printf '\033[2m')
  GREEN=$(printf '\033[32m'); YELLOW=$(printf '\033[33m')
  RED=$(printf '\033[31m'); RESET=$(printf '\033[0m')
else
  BOLD=""; DIM=""; GREEN=""; YELLOW=""; RED=""; RESET=""
fi

say()   { printf '%s\n' "$*"; }
head2() { printf '\n%s%s%s\n' "$BOLD" "$*" "$RESET"; }
ok()    { printf '  %s✓%s %s\n' "$GREEN" "$RESET" "$*"; }
warn()  { printf '  %s!%s %s\n' "$YELLOW" "$RESET" "$*"; }
fail()  { printf '  %s✗%s %s\n' "$RED" "$RESET" "$*"; }
note()  { printf '    %s%s%s\n' "$DIM" "$*" "$RESET"; }

MANUAL_STEPS=()
remember_manual() { MANUAL_STEPS+=("$1"); }

# --------------------------------------------------------------------------
# arguments
# --------------------------------------------------------------------------
while [ $# -gt 0 ]; do
  case "$1" in
    --check)  CHECK_ONLY=1 ;;
    --global) SCOPE_FLAG="--global"; SCOPE_DESC="your home directory (~/.claude)" ;;
    --agent)  shift; AGENT="${1:?--agent needs a value}" ;;
    -h|--help)
      sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'
      exit 0 ;;
    *) fail "unknown option: $1"; exit 2 ;;
  esac
  shift
done

if [ -n "$SCOPE_FLAG" ]; then
  SKILL_DIR="$HOME/.claude/skills"
  PLUGIN_SCOPE="--scope user"
else
  SKILL_DIR="$PWD/.claude/skills"
  # project scope records plugins in ./.claude/settings.json, so they version
  # with the repo instead of living only in this machine's ~/.claude
  PLUGIN_SCOPE="--scope project"
fi

head2 "Agent skills for the oak frame builder"
say "  target agent : $AGENT"
say "  scope        : $SCOPE_DESC"
say "  skills dir   : $SKILL_DIR"

# --------------------------------------------------------------------------
# prerequisites
# --------------------------------------------------------------------------
head2 "Prerequisites"

missing_prereq=0

if command -v node >/dev/null 2>&1; then
  node_major=$(node -v | sed 's/^v\([0-9]*\).*/\1/')
  if [ "$node_major" -ge 18 ] 2>/dev/null; then
    ok "node $(node -v)"
  else
    fail "node $(node -v) — the skills CLI wants Node 18 or newer"
    missing_prereq=1
  fi
else
  fail "node not found — install Node 18+ first"
  missing_prereq=1
fi

command -v npx  >/dev/null 2>&1 && ok "npx"  || { fail "npx not found";  missing_prereq=1; }
command -v git  >/dev/null 2>&1 && ok "git"  || { fail "git not found";  missing_prereq=1; }

if command -v claude >/dev/null 2>&1; then
  ok "claude CLI"
  HAVE_CLAUDE_CLI=1
else
  warn "claude CLI not on PATH — plugin steps will be printed for you to run"
  HAVE_CLAUDE_CLI=0
fi

if [ "$missing_prereq" -eq 1 ]; then
  fail "fix the above and re-run"
  exit 1
fi

# --------------------------------------------------------------------------
# --check: report and stop
# --------------------------------------------------------------------------
report_skill() {
  if [ -f "$SKILL_DIR/$1/SKILL.md" ]; then ok "$1"; else warn "$1 — not installed"; fi
}

if [ "$CHECK_ONLY" -eq 1 ]; then
  head2 "Installed skills"
  for s in "${OSMANI_SKILLS[@]}" "${POCOCK_SKILLS[@]}"; do report_skill "$s"; done
  head2 "Project skills (you write these — see the brief)"
  for s in face-mapping compas-timber-api btlx-processings adding-a-joint; do
    report_skill "$s"
  done
  say ""
  exit 0
fi

# --------------------------------------------------------------------------
# plugins
# --------------------------------------------------------------------------
head2 "Plugins"

install_plugin() {
  local name="$1" marketplace="$2" pkg="$3"
  if [ "$HAVE_CLAUDE_CLI" -eq 0 ]; then
    warn "$name — run these inside Claude Code:"
    note "/plugin marketplace add $marketplace"
    note "/plugin install $pkg"
    remember_manual "$name: /plugin marketplace add $marketplace  then  /plugin install $pkg"
    return
  fi

  if claude plugin marketplace add "$marketplace" $PLUGIN_SCOPE >/dev/null 2>&1; then
    note "marketplace $marketplace registered"
  else
    note "marketplace $marketplace already registered, or add failed"
  fi

  if claude plugin install "$pkg" $PLUGIN_SCOPE >/dev/null 2>&1; then
    ok "$name"
  else
    warn "$name — CLI install failed; run inside Claude Code instead:"
    note "/plugin install $pkg"
    remember_manual "$name: /plugin install $pkg"
  fi
}

# Superpowers ships through Anthropic's official marketplace. Its name differs
# between installs (claude-plugins-official locally, anthropic-plugin-directory in
# Claude Code cloud sessions), so try both.
if [ "$HAVE_CLAUDE_CLI" -eq 1 ] && {
     claude plugin install superpowers@claude-plugins-official $PLUGIN_SCOPE >/dev/null 2>&1 ||
     claude plugin install superpowers@anthropic-plugin-directory $PLUGIN_SCOPE >/dev/null 2>&1; }; then
  ok "superpowers"
else
  warn "superpowers — run inside Claude Code:"
  note "/plugin install superpowers@claude-plugins-official"
  remember_manual "superpowers: /plugin install superpowers@claude-plugins-official"
fi

install_plugin "ponytail" "DietrichGebert/ponytail" "ponytail@ponytail"

# --------------------------------------------------------------------------
# individual skills
# --------------------------------------------------------------------------
head2 "Skills"

install_skills() {
  local repo="$1"; shift
  local args=()
  for s in "$@"; do args+=(--skill "$s"); done

  say "  from $repo:"
  for s in "$@"; do note "$s"; done

  # shellcheck disable=SC2086
  if npx -y skills@latest add "$repo" "${args[@]}" --agent "$AGENT" $SCOPE_FLAG --yes; then
    for s in "$@"; do
      if [ -f "$SKILL_DIR/$s/SKILL.md" ]; then ok "$s"; else warn "$s — installed but SKILL.md not found at the expected path"; fi
    done
  else
    fail "install from $repo failed"
    remember_manual "npx -y skills@latest add $repo ${args[*]} --agent $AGENT $SCOPE_FLAG --yes"
  fi
}

install_skills "$OSMANI_REPO" "${OSMANI_SKILLS[@]}"
install_skills "$POCOCK_REPO" "${POCOCK_SKILLS[@]}"

# --------------------------------------------------------------------------
# backfill addyosmani's shared references/
#
# A per-skill install copies only skills/<name>/ and leaves the repo-level
# references/ directory behind, so any checklist a skill points at is
# missing. Upstream issue #361. Copy them in by hand.
# --------------------------------------------------------------------------
head2 "Shared reference checklists"

TMPDIR_CLONE="$(mktemp -d)"
cleanup() { rm -rf "$TMPDIR_CLONE"; }
trap cleanup EXIT

if git clone --depth 1 --quiet "https://github.com/$OSMANI_REPO.git" "$TMPDIR_CLONE/osmani" 2>/dev/null; then
  if [ -d "$TMPDIR_CLONE/osmani/references" ]; then
    copied=0
    for s in "${OSMANI_SKILLS[@]}"; do
      if [ -d "$SKILL_DIR/$s" ]; then
        mkdir -p "$SKILL_DIR/$s/references"
        cp -R "$TMPDIR_CLONE/osmani/references/." "$SKILL_DIR/$s/references/"
        copied=$((copied + 1))
      fi
    done
    if [ "$copied" -gt 0 ]; then
      ok "references/ copied into $copied skill(s)"
      note "works around addyosmani/agent-skills#361"
    else
      warn "nothing to backfill — no addyosmani skills were installed"
    fi
  else
    warn "no references/ directory in the clone — upstream layout may have changed"
  fi
else
  warn "could not clone $OSMANI_REPO — skills will work, but checklist links may dangle"
  remember_manual "copy references/ from https://github.com/$OSMANI_REPO into each installed skill"
fi

# --------------------------------------------------------------------------
# scaffold the project's own skills
# --------------------------------------------------------------------------
head2 "Project skills"

scaffold() {
  local name="$1" when="$2" body="$3"
  local dir="$SKILL_DIR/$name"
  if [ -f "$dir/SKILL.md" ]; then
    ok "$name — already exists, left alone"
    return
  fi
  mkdir -p "$dir"
  cat > "$dir/SKILL.md" <<EOF
---
name: $name
description: $when
---

<!--
  PLACEHOLDER — not yet written, and that is deliberate.

  $body

  Until there is real content here, this skill should stay empty. A skill
  full of guesses is worse than no skill, because it will be trusted.
-->
EOF
  ok "$name — placeholder created"
}

scaffold "face-mapping" \
  "PLACEHOLDER. Write after phase 0.5. The verified mapping between BTLx reference sides and carpenter face words." \
  "Fill this in the day the face-mapping matrix passes. It is the highest-value skill in the project."

scaffold "compas-timber-api" \
  "PLACEHOLDER. Verified facts about the pinned compas_timber version, and the rule to read installed source before using a joint class." \
  "Fill this in once you have corrected the same stale-API mistake twice."

scaffold "btlx-processings" \
  "PLACEHOLDER. Which BTLx processings exist, their parameters, reference-side rules, and the XSD validation requirement." \
  "Fill this in as you confirm each processing against the published spec."

scaffold "adding-a-joint" \
  "PLACEHOLDER. The repeating procedure for adding a joint: ladder, factory, golden file, both test models, face checksum." \
  "Fill this in after you have added the second joint and know the real steps."

# --------------------------------------------------------------------------
# summary
# --------------------------------------------------------------------------
head2 "Summary"

for s in "${OSMANI_SKILLS[@]}" "${POCOCK_SKILLS[@]}"; do report_skill "$s"; done

if [ "${#MANUAL_STEPS[@]}" -gt 0 ]; then
  head2 "Still to do by hand"
  for step in "${MANUAL_STEPS[@]}"; do warn "$step"; done
fi

head2 "Next"
say "  1. Start Claude Code and confirm each skill actually triggers."
say "     A skill that silently fails to fire is worse than no skill."
say "  2. Run ./install-skills.sh --check any time to see what is present."
say "  3. Leave the four placeholders empty until you have findings to put in them."
say ""
