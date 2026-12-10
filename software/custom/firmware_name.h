#ifndef ECRU_FIRMWARE_NAME_H
#define ECRU_FIRMWARE_NAME_H

#ifdef ECRU_BUILD
#include "ecru_build.h"

// A complete line in the application lets firmware browsers read its label
// from either installer format before starting it.
#define ECRU_FIRMWARE_NAME_LINE "Firmware name:      " ECRU_FIRMWARE_NAME "\n"
#define ECRU_BASE_VERSION_LINE "Base version:       " APPL_VERSION_ASCII "\n"
#endif

#endif
