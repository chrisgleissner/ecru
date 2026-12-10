# One London build date for every sub-make of a build, so the application and
# the installer's FPGA headers cannot disagree when a build crosses midnight.
# The nightly workflow passes ECRU_BUILD_DATE in.
ifndef ECRU_BUILD_DATE
ECRU_BUILD_DATE := $(shell TZ=Europe/London date +%F)
endif
export ECRU_BUILD_DATE
