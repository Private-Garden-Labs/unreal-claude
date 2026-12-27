#pragma once
#include "CoreMinimal.h"

// Both regions use this same dependency graph. Each edge sends a request
// and its reply. The atlas, door signs and NPCs share service indices.
namespace RegionServices
{
    enum EService : int32 { Balancer, Web, API, Queue, Worker, Cache, Objects, Database, Count };
    struct FService { const TCHAR* Name; const TCHAR* Tier; const TCHAR* Diagnostic; int32 Level; };
    inline constexpr FService Nodes[]={
        {TEXT("LOAD BALANCER"),TEXT("01  INGRESS"),TEXT("Routing to Web and API"),0},
        {TEXT("WEB SERVER"),TEXT("02  APPLICATION"),TEXT("Serving the API dashboard"),1},
        {TEXT("API"),TEXT("02  APPLICATION"),TEXT("Checking GET /health"),1},
        {TEXT("QUEUE"),TEXT("03  BACKGROUND JOBS"),TEXT("Dispatching the next job"),2},
        {TEXT("WORKER"),TEXT("03  BACKGROUND JOBS"),TEXT("Processing queued jobs"),2},
        {TEXT("CACHE"),TEXT("04  DATA"),TEXT("Checking the response cache"),3},
        {TEXT("OBJECT STORE"),TEXT("04  DATA"),TEXT("Saving worker output"),3},
        {TEXT("DATABASE"),TEXT("04  DATA"),TEXT("Reading request records"),3}
    };
    static_assert(UE_ARRAY_COUNT(Nodes)==Count);
    struct FRoute { EService From; EService To; };
    inline constexpr FRoute Routes[]={
        {Balancer,Web},{Balancer,API},{Web,API},{API,Queue},{Queue,Worker},
        {API,Cache},{API,Database},{Worker,Database},{Worker,Objects}
    };
    inline FString Dependencies(int32 Index)
    {
        FString Line;
        for(auto Link:Routes)
            if(Link.From==Index)
            {
                if(!Line.IsEmpty())Line+=TEXT("   /   ");
                Line+=Nodes[Link.To].Name;
            }
        return Line;
    }
}
