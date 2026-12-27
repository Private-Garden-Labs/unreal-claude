#include "AgentHeadquarters.h"
#include "WattleCreek.h"
#include "Engine/World.h"
#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/SecureHash.h"
#include "Serialization/JsonSerializer.h"

namespace TownMemory
{
    static FString Path()
    {
        return FPaths::ProjectSavedDir()/TEXT("SaveGames/WattleCreek-v1.json");
    }
    static FString Key(const FAgentProject& Project)
    {
        const FTCHARToUTF8 Bytes(*Project.Folder);
        return FMD5::HashBytes(reinterpret_cast<const uint8*>(Bytes.Get()),Bytes.Length());
    }
}

FString FAgentSession::Person() const
{
    if(Resident!=INDEX_NONE)return Wattle::Locals[Resident];
    static const TCHAR* Desk[][6]={
        {TEXT("Rowan"),TEXT("Max"),TEXT("Sam"),TEXT("Noah"),TEXT("Archie"),TEXT("Jules")},
        {TEXT("Ada"),TEXT("Flo"),TEXT("Nora"),TEXT("Evie"),TEXT("Elise"),TEXT("Olive")},
        {TEXT("Morgan"),TEXT("Quinn"),TEXT("Avery"),TEXT("Billie"),TEXT("Ellis"),TEXT("Scout")}
    };
    return Desk[int32(Provider)][(Id-1)%6];
}

FString FAgentSession::Job() const
{
    if(Resident==INDEX_NONE)return Claude()?TEXT("Engineer"):Provider==EAgentProvider::Codex?TEXT("Developer"):TEXT("Analyst");
    return Resident<Wattle::Couriers?TEXT("Courier"):Wattle::Roles[(Resident-Wattle::Couriers)%RegionServices::Count];
}

int32 AAgentHeadquarters::Meet(int32 Resident,const FString& Context)
{
    check(Resident>=0 && Resident<Wattle::Residents);
    auto* Found=Roster().FindByPredicate([Resident](const auto& Session){return Session->Resident==Resident;});
    const int32 Id=Found?(*Found)->Id:Recruit(Resident<Wattle::Couriers && Resident%2?EAgentProvider::ClaudeCode:EAgentProvider::Codex);
    auto Agent=Find(Id);
    Agent->Resident=Resident;
    Agent->Context=Context;
    ++Agent->Encounters;
    Remember();
    return Id;
}

void AAgentHeadquarters::Notify(const FString& Text,float Seconds)
{
    ConversationLine=Text;
    ConversationUntil=GetWorld()->GetTimeSeconds()+Seconds;
    Until=FMath::Max(Until,float(ConversationUntil+4.));
}

// Store conversation handles, never prompts, tool logs, replies or credentials.
// A missing project stays in the file until its workspace is available again.
void AAgentHeadquarters::Remember() const
{
    if(Preview || Projects.IsEmpty() || FParse::Param(FCommandLine::Get(),TEXT("ExchangeCheck")))return;
    TSharedPtr<FJsonObject> Root;
    FString Data;
    if(FFileHelper::LoadFileToString(Data,*TownMemory::Path()) &&
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Data),Root))return;
    if(!Root)Root=MakeShared<FJsonObject>();
    Root->SetNumberField(TEXT("chapter"),Chapter);
    Root->SetNumberField(TEXT("sender"),Sender);
    for(const auto& P:Projects)
    {
        if(P.NextId==1)continue;
        auto Record=MakeShared<FJsonObject>();
        Record->SetNumberField(TEXT("next"),P.NextId);
        TArray<TSharedPtr<FJsonValue>> Team;
        for(const auto& A:P.Agents)
        {
            auto Row=MakeShared<FJsonObject>();
            Row->SetNumberField(TEXT("id"),A->Id);
            Row->SetNumberField(TEXT("desk"),A->Slot);
            Row->SetNumberField(TEXT("provider"),int32(A->Provider));
            Row->SetNumberField(TEXT("local"),A->Resident);
            Row->SetNumberField(TEXT("meetings"),A->Encounters);
            Row->SetNumberField(TEXT("done"),A->Completed);
            Row->SetStringField(TEXT("result"),A->Bridge.Busy()?TEXT("Interrupted"):A->LastResult);
            Row->SetStringField(TEXT("thread"),A->Bridge.SessionId);
            Row->SetStringField(TEXT("context"),A->Context);
            Team.Add(MakeShared<FJsonValueObject>(Row));
        }
        Record->SetArrayField(TEXT("team"),Team);
        Root->SetObjectField(TownMemory::Key(P),Record);
    }
    Data.Reset();
    const FString File=TownMemory::Path(), Temp=File+TEXT(".tmp");
    if(!FJsonSerializer::Serialize(Root.ToSharedRef(),TJsonWriterFactory<>::Create(&Data)) ||
       !FFileHelper::SaveStringToFile(Data,*Temp,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM) ||
       !IFileManager::Get().Move(*File,*Temp,true))
        UE_LOG(LogTemp,Warning,TEXT("Could not save town memory"));
}

void AAgentHeadquarters::Recall()
{
    if(Preview || FParse::Param(FCommandLine::Get(),TEXT("ExchangeCheck")))return;
    TSharedPtr<FJsonObject> Root;
    FString Data;
    if(!FFileHelper::LoadFileToString(Data,*TownMemory::Path()) ||
       !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Data),Root) || !Root)return;
    Root->TryGetNumberField(TEXT("chapter"),Chapter);
    Root->TryGetNumberField(TEXT("sender"),Sender);
    if(Sender<0 || Sender>=Wattle::Couriers || Chapter<0 || Chapter>UE_ARRAY_COUNT(Wattle::Story))
        Chapter=Sender=INDEX_NONE;
    for(auto& P:Projects)
    {
        const TSharedPtr<FJsonObject>* Record=nullptr;
        const TArray<TSharedPtr<FJsonValue>>* Team=nullptr;
        if(!Root->TryGetObjectField(TownMemory::Key(P),Record) ||
           !(*Record)->TryGetArrayField(TEXT("team"),Team))continue;
        int32 Next=1;
        if((*Record)->TryGetNumberField(TEXT("next"),Next) && Next>0 && Next<MAX_int32/2)P.NextId=Next;
        TSet<int32> Ids,Desks,Locals;
        for(const auto& Item:*Team)
        {
            const TSharedPtr<FJsonObject>* Row=nullptr;
            int32 Provider=0;
            auto A=MakeShared<FAgentSession>();
            if(!Item->TryGetObject(Row) || !(*Row)->TryGetNumberField(TEXT("id"),A->Id) ||
               !(*Row)->TryGetNumberField(TEXT("desk"),A->Slot) ||
               !(*Row)->TryGetNumberField(TEXT("local"),A->Resident) ||
               !(*Row)->TryGetNumberField(TEXT("provider"),Provider) || Provider<0 || Provider>2 ||
               A->Id<1 || A->Id>=P.NextId || Ids.Contains(A->Id) ||
               A->Slot<0 || A->Slot>=P.NextId || (A->Resident==INDEX_NONE && Desks.Contains(A->Slot)) ||
               A->Resident<INDEX_NONE || A->Resident>=Wattle::Residents ||
               (A->Resident>=0 && Locals.Contains(A->Resident)))continue;
            Ids.Add(A->Id);
            if(A->Resident>=0)Locals.Add(A->Resident);else Desks.Add(A->Slot);
            A->Provider=static_cast<EAgentProvider>(Provider);
            A->ProjectName=P.Name;
            A->Started=true;
            (*Row)->TryGetNumberField(TEXT("meetings"),A->Encounters);
            (*Row)->TryGetNumberField(TEXT("done"),A->Completed);
            (*Row)->TryGetStringField(TEXT("result"),A->LastResult);
            (*Row)->TryGetStringField(TEXT("thread"),A->Bridge.SessionId);
            (*Row)->TryGetStringField(TEXT("context"),A->Context);
            P.Agents.Add(A);
        }
        UE_LOG(LogTemp,Display,TEXT("Wattle Creek restored %d people, chapter %d"),P.Agents.Num(),Chapter);
    }
}
