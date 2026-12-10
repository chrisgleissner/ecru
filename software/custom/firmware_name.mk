# The nightly workflow supplies the release date. Standalone builds use today.
ECRU_BUILD_DATE ?= $(shell TZ=Europe/London date +%F)

.PHONY: ecru-build-date
$(OUTPUT)/ecru_build.h: ecru-build-date | $(OUTPUT)
	@printf '%s\n' '$(ECRU_BUILD_DATE)' | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}$$' \
		|| { echo "ECRU_BUILD_DATE must be yyyy-MM-dd" >&2; exit 1; }
	@printf '#define ECRU_FIRMWARE_NAME "Ecru %s"\n' '$(ECRU_BUILD_DATE)' > $@.tmp
	@if cmp -s $@.tmp $@; then rm $@.tmp; else mv $@.tmp $@; fi

routes.o system_info.o: $(OUTPUT)/ecru_build.h
routes.o system_info.o: CPPOPT += -DECRU_BUILD
