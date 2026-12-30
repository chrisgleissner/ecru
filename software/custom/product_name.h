#ifndef ECRU_PRODUCT_NAME_H
#define ECRU_PRODUCT_NAME_H

// The name the device reports. Ecru targets the C64 Ultimate, which shares the
// MK2 board ID. Update files are still matched against the upstream name, see
// getProductUpdateName().
static inline const char *custom_product_name(const char *upstream_name)
{
#if defined(ECRU_BUILD) && U64 == 2
    return "C64 Ultimate";
#else
    return upstream_name;
#endif
}

#endif
