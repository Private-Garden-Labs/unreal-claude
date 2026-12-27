#pragma once

#include "CoreMinimal.h"

// Output only. Feed the current UE trigger loads (0..255) each frame and
// send zero on pause, travel, focus loss and exit. Other platforms use UE.
class FDualSenseUSB
{
public:
    void Update(int32 Left,int32 Right);
private:
#if PLATFORM_WINDOWS
    TSharedPtr<class FExplorerUSBWorker> Worker;
#endif
};
