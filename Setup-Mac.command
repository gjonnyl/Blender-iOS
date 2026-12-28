#!/bin/bash
set -eu
exec /bin/bash "$(dirname "$0")/Build-iPhone.command" setup
