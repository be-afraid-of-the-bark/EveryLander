[SkylandersGiantsProControllerFix]
moduleMatches = 0x62CC63A5

# Display::igCafeInputContext::extensionCallback(channel, type):
#   device = findDevice(channel); if (type != 0xFF) device->type = type;
# findDevice() can return null this early under newer Cemu, so check for it.
.origin = codecave
_extNullCheck:
cmpwi r3, 0
beq _extSkip
stw r10, 0x1c(r3)
_extSkip:
b 0x02229738

0x02229734 = b _extNullCheck
