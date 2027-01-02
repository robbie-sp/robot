#!/usr/bin/env bash
# Builds the scenario's scratch repository in "$1": the journal CLI of
# task-design-plan-accepted-design, with its accepted design.md.
exec "$(dirname "$0")/../task-design-plan-accepted-design/make_repo.sh" "$1"
