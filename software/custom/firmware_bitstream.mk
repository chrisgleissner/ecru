# Label only the copies embedded in the installer.
include $(PATH_SW)/custom/build_date.mk
ECRU_BITSTREAM_LABEL = $(PATH_SW)/custom/firmware_bitstream.py

.PHONY: ecru-bitstream-label
u64e2_50t.swp u64e2_100t.swp: %.swp: $(FPGA_PATH)/%.bit $(ECRU_BITSTREAM_LABEL) ecru-bitstream-label | $(OUTPUT)
	@python3 $(ECRU_BITSTREAM_LABEL) "$<" "$(OUTPUT)/$(@F)" "$(ECRU_BUILD_DATE)"
