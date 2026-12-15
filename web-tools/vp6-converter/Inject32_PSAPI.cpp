#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif
#ifndef WINVER
#define WINVER 0x0601
#endif
#define WIN32_LEAN_AND_MEAN
#define PSAPI_VERSION 1

#include <windows.h>
#include <psapi.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <vector>

#pragma comment(lib, "Psapi.lib")

#if !defined(_M_IX86)
#error Build this injector with the x86 (32-bit) Visual Studio environment.
#endif

static DWORD FindProcessId(const char* processName)
{
    DWORD capacity = 4096;
    std::vector<DWORD> processIds(capacity);
    DWORD bytesNeeded = 0;

    for (;;) {
        if (!EnumProcesses(processIds.data(),
            static_cast<DWORD>(processIds.size() * sizeof(DWORD)),
            &bytesNeeded)) {
            printf("[ERROR] EnumProcesses failed: %lu\n", GetLastError());
            return 0;
        }
        if (bytesNeeded < processIds.size() * sizeof(DWORD)) break;
        processIds.resize(processIds.size() * 2);
    }

    const DWORD count = bytesNeeded / sizeof(DWORD);
    for (DWORD i = 0; i < count; ++i) {
        if (processIds[i] == 0) continue;

        HANDLE process = OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ,
            FALSE, processIds[i]);
        if (!process) continue;

        char imageName[MAX_PATH] = {};
        DWORD length = GetModuleBaseNameA(process, nullptr, imageName, MAX_PATH);
        CloseHandle(process);

        if (length && _stricmp(imageName, processName) == 0)
            return processIds[i];
    }
    return 0;
}

static uintptr_t FindRemoteLoadLibraryA(HANDLE process)
{
    HMODULE localKernel = GetModuleHandleA("kernel32.dll");
    FARPROC localProc = localKernel ? GetProcAddress(localKernel, "LoadLibraryA") : nullptr;
    if (!localKernel || !localProc) return 0;

    // GetProcAddress may return a forwarded export in KernelBase.dll.
    // Find the actual owning module, then apply its RVA to the remote module.
    HMODULE localOwner = nullptr;
    if (!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
        reinterpret_cast<LPCSTR>(localProc), &localOwner) || !localOwner) {
        return 0;
    }

    char ownerPath[MAX_PATH] = {};
    if (!GetModuleFileNameA(localOwner, ownerPath, MAX_PATH)) {
        FreeLibrary(localOwner);
        return 0;
    }
    const char* ownerName = strrchr(ownerPath, '\\');
    ownerName = ownerName ? ownerName + 1 : ownerPath;

    const uintptr_t localBase = reinterpret_cast<uintptr_t>(localOwner);
    const uintptr_t offset = reinterpret_cast<uintptr_t>(localProc) - localBase;

    DWORD needed = 0;
    std::vector<HMODULE> modules(256);
    if (!EnumProcessModules(process, modules.data(),
        static_cast<DWORD>(modules.size() * sizeof(HMODULE)), &needed)) {
        printf("[ERROR] EnumProcessModules failed: %lu\n", GetLastError());
        FreeLibrary(localOwner);
        return 0;
    }

    while (needed > modules.size() * sizeof(HMODULE)) {
        modules.resize((needed / sizeof(HMODULE)) + 32);
        if (!EnumProcessModules(process, modules.data(),
            static_cast<DWORD>(modules.size() * sizeof(HMODULE)), &needed)) {
            printf("[ERROR] EnumProcessModules retry failed: %lu\n", GetLastError());
            FreeLibrary(localOwner);
            return 0;
        }
    }

    const DWORD count = needed / sizeof(HMODULE);
    uintptr_t remoteBase = 0;
    for (DWORD i = 0; i < count; ++i) {
        char moduleName[MAX_PATH] = {};
        if (GetModuleBaseNameA(process, modules[i], moduleName, MAX_PATH) &&
            _stricmp(moduleName, ownerName) == 0) {
            remoteBase = reinterpret_cast<uintptr_t>(modules[i]);
            break;
        }
    }

    FreeLibrary(localOwner);
    return remoteBase ? remoteBase + offset : 0;
}

int main(int argc, char** argv)
{
    const char* processName = (argc >= 2) ? argv[1] : "nbalive06.exe";
    if (argc < 3) {
        printf("Usage: Inject32_PSAPI.exe nbalive06.exe \"full-path\\NBA06_D3D9PresentProbe.dll\"\n");
        printf("Run NBA Live 06 through your existing DxWnd profile first, then run this tool.\n");
        return 2;
    }

    char dllPath[MAX_PATH] = {};
    DWORD pathLength = GetFullPathNameA(argv[2], MAX_PATH, dllPath, nullptr);
    if (pathLength == 0 || pathLength >= MAX_PATH) {
        printf("[ERROR] Invalid DLL path.\n");
        return 3;
    }

    DWORD pid = FindProcessId(processName);
    if (!pid) {
        printf("[ERROR] Process not found or access denied: %s\n", processName);
        return 4;
    }
    printf("[INFO] Target PID: %lu\n", static_cast<unsigned long>(pid));

    HANDLE process = OpenProcess(PROCESS_CREATE_THREAD | PROCESS_QUERY_INFORMATION |
        PROCESS_VM_OPERATION | PROCESS_VM_WRITE | PROCESS_VM_READ, FALSE, pid);
    if (!process) {
        printf("[ERROR] OpenProcess failed: %lu\n", GetLastError());
        printf("Run this tool with the same Windows privilege level as the game.\n");
        return 5;
    }

    const SIZE_T bytes = strlen(dllPath) + 1;
    void* remotePath = VirtualAllocEx(process, nullptr, bytes,
        MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!remotePath) {
        printf("[ERROR] VirtualAllocEx failed: %lu\n", GetLastError());
        CloseHandle(process);
        return 6;
    }

    SIZE_T written = 0;
    if (!WriteProcessMemory(process, remotePath, dllPath, bytes, &written) ||
        written != bytes) {
        printf("[ERROR] WriteProcessMemory failed: %lu\n", GetLastError());
        VirtualFreeEx(process, remotePath, 0, MEM_RELEASE);
        CloseHandle(process);
        return 7;
    }

    uintptr_t remoteLoadLibrary = FindRemoteLoadLibraryA(process);
    if (!remoteLoadLibrary) {
        printf("[ERROR] Could not resolve remote LoadLibraryA.\n");
        VirtualFreeEx(process, remotePath, 0, MEM_RELEASE);
        CloseHandle(process);
        return 8;
    }

    HANDLE thread = CreateRemoteThread(process, nullptr, 0,
        reinterpret_cast<LPTHREAD_START_ROUTINE>(remoteLoadLibrary),
        remotePath, 0, nullptr);
    if (!thread) {
        printf("[ERROR] CreateRemoteThread failed: %lu\n", GetLastError());
        VirtualFreeEx(process, remotePath, 0, MEM_RELEASE);
        CloseHandle(process);
        return 9;
    }

    DWORD waitResult = WaitForSingleObject(thread, 10000);
    if (waitResult != WAIT_OBJECT_0) {
        // Keep remotePath allocated while the remote thread may still use it.
        printf("[ERROR] Remote LoadLibrary thread timed out or wait failed.\n");
        CloseHandle(thread);
        CloseHandle(process);
        return 10;
    }

    DWORD moduleResult = 0;
    if (!GetExitCodeThread(thread, &moduleResult)) {
        printf("[ERROR] GetExitCodeThread failed: %lu\n", GetLastError());
    }
    CloseHandle(thread);
    VirtualFreeEx(process, remotePath, 0, MEM_RELEASE);
    CloseHandle(process);

    if (moduleResult == 0) {
        printf("[ERROR] LoadLibraryA returned NULL.\n");
        return 11;
    }

    printf("[OK] Probe DLL injected. Remote module handle: 0x%08lX\n",
        static_cast<unsigned long>(moduleResult));
    printf("Check %%TEMP%%\\NBA06_D3D9PresentProbe.log after returning to the game.\n");
    return 0;
}
