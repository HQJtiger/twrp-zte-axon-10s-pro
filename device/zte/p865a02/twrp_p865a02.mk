# TWRP product for ZTE Axon 10s Pro (P865A02 / A2020SP)
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/base.mk)
$(call inherit-product, vendor/twrp/config/common.mk)
$(call inherit-product, device/zte/p865a02/device.mk)

PRODUCT_DEVICE := p865a02
PRODUCT_NAME := twrp_p865a02
PRODUCT_BRAND := zte
PRODUCT_MODEL := A2020SP
PRODUCT_MANUFACTURER := zte
PRODUCT_RELEASE_NAME := p865a02
