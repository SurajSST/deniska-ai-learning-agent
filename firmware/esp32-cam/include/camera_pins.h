#pragma once

// Local file is git-ignored. Populate only from the verified PCB pinout.
#include "camera_pins.local.h"

#if !defined(DENISKA_CAM_PIN_PWDN) || !defined(DENISKA_CAM_PIN_RESET) || \
    !defined(DENISKA_CAM_PIN_XCLK) || !defined(DENISKA_CAM_PIN_SIOD) || \
    !defined(DENISKA_CAM_PIN_SIOC) || !defined(DENISKA_CAM_PIN_D0) || \
    !defined(DENISKA_CAM_PIN_D1) || !defined(DENISKA_CAM_PIN_D2) || \
    !defined(DENISKA_CAM_PIN_D3) || !defined(DENISKA_CAM_PIN_D4) || \
    !defined(DENISKA_CAM_PIN_D5) || !defined(DENISKA_CAM_PIN_D6) || \
    !defined(DENISKA_CAM_PIN_D7) || !defined(DENISKA_CAM_PIN_VSYNC) || \
    !defined(DENISKA_CAM_PIN_HREF) || !defined(DENISKA_CAM_PIN_PCLK)
#error "camera_pins.local.h must define the complete verified camera pin map"
#endif
