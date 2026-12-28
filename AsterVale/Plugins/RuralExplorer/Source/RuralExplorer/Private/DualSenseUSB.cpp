#include "DualSenseUSB.h"

#if PLATFORM_WINDOWS
#include "HAL/Runnable.h"
#include "HAL/RunnableThread.h"
#include "HAL/Event.h"
#include "Windows/WindowsHWrapper.h"
#include "Windows/AllowWindowsPlatformTypes.h"
THIRD_PARTY_INCLUDES_START
extern "C"
{
#include <hidsdi.h>
}
THIRD_PARTY_INCLUDES_END
#include "Windows/HideWindowsPlatformTypes.h"

namespace ExplorerUSB
{
    // DualSense USB report 02. Only enable the two trigger blocks.
    // See github.com/osyka-yuri/InputNext/blob/main/docs/dualsense-usb.md
    // and github.com/nowrep/dualsensectl for the ten-zone packing.
    struct FReport
    {
        uint8 Bytes[64]={0x02,0x0c};
        constexpr FReport(int32 Left,int32 Right)
        {
            Encode(11,2,Right);
            Encode(22,1,Left);
        }
        constexpr void Encode(int32 Offset,int32 Start,int32 Strength)
        {
            if(Strength<=0){Bytes[Offset]=0x05;return;}
            Bytes[Offset]=0x21;
            // Use the lower half of available motor forces, even at full load.
            const uint32 Level=Strength>96?3:Strength>64?2:Strength>32?1:0;
            const uint32 Mask=1024u-(1u<<Start);
            Bytes[Offset+1]=uint8(Mask);
            Bytes[Offset+2]=uint8(Mask>>8);
            uint32 Packed=0;
            for(int32 Zone=Start;Zone<10;++Zone)Packed|=Level<<(Zone*3);
            for(int32 I=0;I<4;++I)Bytes[Offset+3+I]=uint8(Packed>>(I*8));
        }
    };
    static_assert(FReport(0,0).Bytes[11]==5 && FReport(0,0).Bytes[22]==5);
    static_assert(FReport(112,0).Bytes[23]==0xfe && FReport(112,0).Bytes[24]==3);
    static_assert(FReport(0,64).Bytes[12]==0xfc && FReport(0,64).Bytes[14]==0x40);

    // RawInput provides the actual collection path without changing window
    // registrations or consuming any input. Only support the stock wired pad.
    static HANDLE Open(DWORD& Length)
    {
        UINT Count=0;
        if(GetRawInputDeviceList(nullptr,&Count,sizeof(RAWINPUTDEVICELIST))!=0 || !Count || Count>1024)return INVALID_HANDLE_VALUE;
        TArray<RAWINPUTDEVICELIST> Devices;
        Devices.SetNumUninitialized(Count);
        const UINT Found=GetRawInputDeviceList(Devices.GetData(),&Count,sizeof(RAWINPUTDEVICELIST));
        if(Found>UINT(Devices.Num()))return INVALID_HANDLE_VALUE;
        FString Path;
        for(UINT I=0;I<Found;++I)
        {
            const auto& Raw=Devices[I];
            if(Raw.dwType!=RIM_TYPEHID)continue;
            RID_DEVICE_INFO Info{};
            UINT Size=Info.cbSize=sizeof(Info);
            if(GetRawInputDeviceInfoW(Raw.hDevice,RIDI_DEVICEINFO,&Info,&Size)!=sizeof(Info) ||
               Info.hid.dwVendorId!=0x054c || Info.hid.dwProductId!=0x0ce6 ||
               Info.hid.usUsagePage!=1 || Info.hid.usUsage!=5)continue;
            alignas(4) WCHAR Name[1024]={};
            Size=UE_ARRAY_COUNT(Name)-1;
            if(GetRawInputDeviceInfoW(Raw.hDevice,RIDI_DEVICENAME,Name,&Size)>=UE_ARRAY_COUNT(Name))continue;
            const FString Candidate(Name);
            if(!Candidate.Contains(TEXT("HID#VID_054C&PID_0CE6&MI_03")))continue;
            if(!Path.IsEmpty())return INVALID_HANDLE_VALUE; // ambiguous local player
            Path=Candidate;
        }
        if(Path.IsEmpty())return INVALID_HANDLE_VALUE;
        HANDLE Device=CreateFileW(*Path,GENERIC_WRITE,FILE_SHARE_READ|FILE_SHARE_WRITE,
                                  nullptr,OPEN_EXISTING,FILE_FLAG_OVERLAPPED,nullptr);
        if(Device==INVALID_HANDLE_VALUE)return Device;
        PHIDP_PREPARSED_DATA Data=nullptr;
        HIDP_CAPS Caps{};
        if(HidD_GetPreparsedData(Device,&Data))
        {
            const bool Supported=HidP_GetCaps(Data,&Caps)==HIDP_STATUS_SUCCESS &&
                Caps.UsagePage==1 && Caps.Usage==5 && Caps.InputReportByteLength==64 &&
                (Caps.OutputReportByteLength==48 || Caps.OutputReportByteLength==64);
            HidD_FreePreparsedData(Data);
            if(Supported){Length=Caps.OutputReportByteLength;return Device;}
        }
        CloseHandle(Device);
        return INVALID_HANDLE_VALUE;
    }

    static bool Send(HANDLE Device,DWORD Length,uint32 Setting)
    {
        const FReport Report(Setting&255,(Setting>>8)&255);
        OVERLAPPED Request{};
        Request.hEvent=CreateEventW(nullptr,true,false,nullptr);
        if(!Request.hEvent)return false;
        DWORD Sent=0;
        bool Ok=WriteFile(Device,Report.Bytes,Length,&Sent,&Request)!=0;
        if(!Ok && GetLastError()==ERROR_IO_PENDING)
        {
            if(WaitForSingleObject(Request.hEvent,80)!=WAIT_OBJECT_0)CancelIoEx(Device,&Request);
            // Keep the report and OVERLAPPED alive through cancellation.
            Ok=GetOverlappedResult(Device,&Request,&Sent,true)!=0;
        }
        CloseHandle(Request.hEvent);
        return Ok && Sent==Length;
    }
}

class FExplorerUSBWorker final : public FRunnable
{
    FEvent* Wake=FPlatformProcess::GetSynchEventFromPool(false);
    std::atomic<uint32> Demand{0};
    std::atomic<double> LastFrame{0};
    std::atomic<bool> Closing{false};
    FRunnableThread* Thread=nullptr;
public:
    FExplorerUSBWorker(){Thread=FRunnableThread::Create(this,TEXT("Explorer.DualSenseUSB"),0,TPri_BelowNormal);}
    ~FExplorerUSBWorker() override
    {
        Stop();
        if(Thread){Thread->WaitForCompletion();delete Thread;}
        FPlatformProcess::ReturnSynchEventToPool(Wake);
    }
    void Stop() override{Closing=true;Wake->Trigger();}
    void Update(uint32 Setting)
    {
        if(Setting)LastFrame=FPlatformTime::Seconds();
        if(Demand.exchange(Setting)!=Setting)Wake->Trigger();
    }
    uint32 Run() override
    {
        HANDLE Pad=INVALID_HANDLE_VALUE;
        DWORD Length=0;
        uint32 Applied=0;
        double RetryAt=0,RefreshAt=0;
        auto Release=[&]()
        {
            if(Pad==INVALID_HANDLE_VALUE)return;
            ExplorerUSB::Send(Pad,Length,0);
            CloseHandle(Pad);
            Pad=INVALID_HANDLE_VALUE;
            Applied=0;
        };
        while(!Closing)
        {
            Wake->Wait(Demand.load()?100u:MAX_uint32);
            const double Now=FPlatformTime::Seconds();
            if(Closing || !Demand.load() || Now-LastFrame.load()>.75){Release();continue;}
            if(Pad==INVALID_HANDLE_VALUE && Now>=RetryAt)
            {
                RetryAt=Now+2;
                Pad=ExplorerUSB::Open(Length);
            }
            const uint32 Next=Demand.load();
            if(Pad==INVALID_HANDLE_VALUE || !Next || Closing || FPlatformTime::Seconds()-LastFrame.load()>.75)continue;
            if(Applied==Next && Now<RefreshAt)continue;
            // A sparse refresh also detects a cable pulled during a long pedal.
            if(!ExplorerUSB::Send(Pad,Length,Next)){Release();continue;}
            Applied=Next;
            RefreshAt=Now+1;
        }
        Release();
        return 0;
    }
};
#endif

void FDualSenseUSB::Update(int32 Left,int32 Right)
{
#if PLATFORM_WINDOWS
    const uint32 Setting=uint32(FMath::Clamp(Left,0,255)) | (uint32(FMath::Clamp(Right,0,255))<<8);
    if(!Worker && Setting)Worker=MakeShared<FExplorerUSBWorker>();
    if(Worker)Worker->Update(Setting);
#endif
}
