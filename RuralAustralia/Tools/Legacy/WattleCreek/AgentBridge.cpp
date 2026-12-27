#include "AgentBridge.h"
#include "AgentHeadquarters.h"
#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    TSharedPtr<FJsonObject> ParseAgentJson(const FString& Text)
    {
        TSharedPtr<FJsonObject> Result;
        FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Result);
        return Result;
    }
}

TArray<FAgentProject> FAgentProject::Load()
{
    TArray<FAgentProject> Projects;
    // The local list is shared by Play, staging builds and editor launches.
    FString Root=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir());
    FPaths::NormalizeDirectoryName(Root);
    FString Text;
    for(int32 I=0;I<5;++I)
    {
        if(FFileHelper::LoadFileToString(Text,*(Root/TEXT("AgentProjects.local.json"))) ||
           FFileHelper::LoadFileToString(Text,*(Root/TEXT("AgentProjects.json"))))break;
        Root=FPaths::GetPath(Root);
    }
    const auto Config=ParseAgentJson(Text);
    const TArray<TSharedPtr<FJsonValue>>* Items=nullptr;
    if(Config && Config->TryGetArrayField(TEXT("projects"),Items))
        for(const auto& Item:*Items)
        {
            const TSharedPtr<FJsonObject>* Object=nullptr;
            FAgentProject Project;
            if(!Item->TryGetObject(Object) || !(*Object)->TryGetStringField(TEXT("name"),Project.Name)
                || !(*Object)->TryGetStringField(TEXT("folder"),Project.Folder)
                || Project.Name.IsEmpty() || Project.Folder.IsEmpty())continue;
            Project.Folder=FPaths::ConvertRelativePathToFull(Root,Project.Folder);
            FPaths::NormalizeDirectoryName(Project.Folder);
            if(!IFileManager::Get().DirectoryExists(*Project.Folder))continue;
            (*Object)->TryGetStringField(TEXT("openCodeModel"),Project.OpenCodeModel);
            (*Object)->TryGetStringArrayField(TEXT("services"),Project.Services);
            Projects.Add(MoveTemp(Project));
        }
    if(!Projects.Num())
    {
        Projects.AddDefaulted_GetRef().Name=TEXT("Offline");
        UE_LOG(LogTemp,Warning,TEXT("No usable project in AgentProjects.json. CLI disabled."));
    }
    return Projects;
}

FAgentBridge::~FAgentBridge()
{
    Stop();
}

void FAgentBridge::Append(TArray<FString>& Log,const FString& Text)
{
    TArray<FString> Rows;
    Text.Replace(TEXT("\t"),TEXT("    ")).ParseIntoArrayLines(Rows);
    for(const FString& Row:Rows)
    {
        for(int32 I=0;I<Row.Len();)
        {
            int32 N=FMath::Min(68,Row.Len()-I);
            if(I+N<Row.Len())
            {
                for(int32 J=N;J>40;--J)
                    if(Row[I+J-1]==' '){N=J;break;}
                if(Row[I+N-1]>=0xd800 && Row[I+N-1]<=0xdbff)--N;
            }
            Log.Add(Row.Mid(I,N));
            I+=N;
        }
    }
    if(Log.Num()>600)Log.RemoveAt(0,Log.Num()-600);
}

bool FAgentBridge::Fail(const FString& Reason)
{
    Status=TEXT("Failed");
    Append(Lines,Reason);
    Release();
    return false;
}

bool FAgentBridge::Start(const FAgentProject& Project,const FString& Provider,const FString& Prompt)
{
    if(Busy() || Prompt.TrimStartAndEnd().IsEmpty())return false;
    Ended=false;
    LastMessage.Reset();
    Tools.Reset();
    Append(Lines,TEXT("> ")+Prompt);
    if(Project.Folder.IsEmpty() || !IFileManager::Get().DirectoryExists(*Project.Folder))
        return Fail(TEXT("Project not found. Check AgentProjects.json."));
    const FString Script=FPaths::ConvertRelativePathToFull(FPaths::ProjectDir()/TEXT("AgentBridge/runner.cjs"));
#if PLATFORM_MAC
    FString Node=TEXT("/opt/homebrew/bin/node");
    if(!IFileManager::Get().FileExists(*Node))Node=TEXT("/usr/local/bin/node");
    if(!IFileManager::Get().FileExists(*Node) || !IFileManager::Get().FileExists(*Script))
        return Fail(TEXT("Install Node.js with Homebrew and check AgentBridge/runner.cjs."));
#else
    const FString Node=FPlatformMisc::GetEnvironmentVariable(TEXT("ProgramFiles"))/TEXT("nodejs/node.exe");
    if(!IFileManager::Get().FileExists(*Node) || !IFileManager::Get().FileExists(*Script))
        return Fail(TEXT("Install Node.js in Program Files and check AgentBridge/runner.cjs."));
#endif
    auto Payload=MakeShared<FJsonObject>();
    Payload->SetStringField(TEXT("provider"),Provider);
    Payload->SetStringField(TEXT("folder"),Project.Folder);
    Payload->SetStringField(TEXT("session"),SessionId);
    Payload->SetStringField(TEXT("model"),Project.OpenCodeModel);
    Payload->SetStringField(TEXT("prompt"),Prompt);
    FString Json;
    FJsonSerializer::Serialize(Payload,TJsonWriterFactory<>::Create(&Json));
    Request=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("AgentRuns")/(FGuid::NewGuid().ToString()+TEXT(".json")));
    void* Writer=nullptr;
    if(!FFileHelper::SaveStringToFile(Json,*Request,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM) ||
        !FPlatformProcess::CreatePipe(Reader,Writer))return Fail(TEXT("Could not prepare the CLI request."));
    const FString Args=FString::Printf(TEXT("\"%s\" \"%s\""),*Script,*Request);
    Process=FPlatformProcess::CreateProc(*Node,*Args,true,true,true,nullptr,0,*FPaths::GetPath(Script),Writer);
    FPlatformProcess::ClosePipe(nullptr,Writer);
    if(!Busy())return Fail(TEXT("Could not launch the CLI adapter."));
    Status=TEXT("Working");
    Activity=FPlatformTime::Seconds();
    return true;
}

void FAgentBridge::Consume()
{
    Buffer+=FPlatformProcess::ReadPipe(Reader);
    FString Record,Rest;
    while(Buffer.Split(TEXT("\n"),&Record,&Rest))
    {
        Buffer=MoveTemp(Rest);
        auto Event=ParseAgentJson(Record);
        FString Type,Text;
        if(!Event || !Event->TryGetStringField(TEXT("type"),Type) || !Event->TryGetStringField(TEXT("text"),Text))continue;
        if(Type==TEXT("session"))SessionId=Text;
        else if(Type==TEXT("tool"))
        {
            Activity=FPlatformTime::Seconds();
            Append(Tools,Text);
            Append(Lines,TEXT("  /  ")+Text);
        }
        else if(Type==TEXT("error") || Type==TEXT("message"))
        {
            if(Type==TEXT("message"))LastMessage=Text;
            Append(Lines,Text);
        }
        else if(Type==TEXT("end")){Ended=true;Status=Text;}
    }
}

bool FAgentBridge::Poll()
{
    if(!Busy())return false;
    Consume();
    if(FPlatformProcess::IsProcRunning(Process))return false;
    Consume();
    if(!Ended)Fail(TEXT("The CLI adapter exited unexpectedly."));
    else Release();
    return true;
}

void FAgentBridge::Release()
{
    if(Reader)FPlatformProcess::ClosePipe(Reader,nullptr);
    Reader=nullptr;
    if(Busy())FPlatformProcess::CloseProc(Process);
    Process.Reset();
    Buffer.Reset();
    if(!Request.IsEmpty())IFileManager::Get().Delete(*Request,false,true,true);
    Request.Reset();
}

void FAgentBridge::Stop()
{
    if(!Busy())return;
    FPlatformProcess::TerminateProc(Process,true);
    Release();
    Status=TEXT("Stopped");
    Append(Lines,TEXT("Turn stopped. Earlier file edits may remain."));
}
