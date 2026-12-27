#pragma once
#include "CoreMinimal.h"

struct FAgentSession;

struct FAgentProject
{
    FString Name, Folder, OpenCodeModel;
    TArray<FString> Services;
    TArray<TSharedPtr<FAgentSession>> Agents;
    int32 NextId=1;
    static TArray<FAgentProject> Load();
};

// The agent owns a single process per turn. Its provider session outlives that process.
class FAgentBridge
{
public:
    ~FAgentBridge();
    bool Start(const FAgentProject& Project,const FString& Provider,const FString& Prompt);
    bool Poll();
    void Stop();
    bool Busy() const { return Process.IsValid(); }
    const FString& State() const { return Status; }
    TArray<FString> Lines, Tools;
    FString SessionId;
    FString LastMessage;
    double Activity=0;
private:
    FProcHandle Process;
    void* Reader=nullptr;
    FString Request, Buffer, Status=TEXT("Ready");
    bool Ended=false;
    void Append(TArray<FString>& Log,const FString& Text);
    void Consume();
    void Release();
    bool Fail(const FString& Reason);
};
