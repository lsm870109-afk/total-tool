#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0601
#endif

#ifndef WINVER
#define WINVER 0x0601
#endif

#define WIN32_LEAN_AND_MEAN

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>

#if !defined(_M_IX86)
#error Build this injector with the x86 (32-bit) Visual Studio environment.
#endif

static DWORD FindProcessId(const char* processName)
{
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snapshot == INVALID_HANDLE_VALUE) return 0;

    PROCESSENTRY32A entry = {};
    entry.dwSize = sizeof(entry);
    DWORD pid = 0;
    if (Process32FirstA(snapshot, &entry)) {
        do {
            if (_stricmp(entry.szExeFile, processName) == 0) {
                pid = entry.th32ProcessID;
                break;
            }
        } while (Process32NextA(snapshot, &entry));
    }
    CloseHandle(snapshot);
    return pid;
}

static uintptr_t FindRemoteLoadLibraryA(DWORD pid)
{
    HMODULE localKernel = GetModuleHandleA("kernel32.dll");
    FARPROC localProc = localKernel ? GetProcAddress(localKernel, "LoadLibraryA") : nullptr;
    if (!localKernel || !localProc) return 0;

    // GetProcAddress may resolve a forwarded export into KernelBase.dll.
    // Determine the module that actually owns the returned address, then
    // apply the same RVA to that module in the target process.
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

    uintptr_t localBase = reinterpret_cast<uintptr_t>(localOwner);
    uintptr_t offset = reinterpret_cast<uintptr_t>(localProc) - localBase;

    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid);
    if (snapshot == INVALID_HANDLE_VALUE) {
        FreeLibrary(localOwner);
        return 0;
    }

    MODULEENTRY32A entry = {};
    entry.dwSize = sizeof(entry);
    uintptr_t remoteBase = 0;
    if (Module32FirstA(snapshot, &entry)) {
        do {
            if (_stricmp(entry.szModule, ownerName) == 0) {
                remoteBase = reinterpret_cast<uintptr_t>(entry.modBaseAddr);
                break;
            }
        } while (Module32NextA(snapshot, &entry));
    }
    CloseHandle(snapshot);
    FreeLibrary(localOwner);
    return remoteBase ? remoteBase + offset : 0;
}

int main(int argc, char** argv)
{
    const char* processName = (argc >= 2) ? argv[1] : "nbalive06.exe";
    if (argc < 3) {
        printf("Usage: Inject32.exe nbalive06.exe \"full-path\\NBA06_D3D9PresentProbe.dll\"\n");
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
        printf("[ERROR] Process not found: %s\n", processName);
        return 4;
    }
    printf("[INFO] Target PID: %lu\n", (unsigned long)pid);

    HANDLE process = OpenProcess(PROCESS_CREATE_THREAD | PROCESS_QUERY_INFORMATION |
        PROCESS_VM_OPERATION | PROCESS_VM_WRITE | PROCESS_VM_READ, FALSE, pid);
    if (!process) {
        printf("[ERROR] OpenProcess failed: %lu\n", GetLastError());
        printf("Run this tool with the same Windows privilege level as the game.\n");
        return 5;
    }

    SIZE_T bytes = strlen(dllPath) + 1;
    void* remotePath = VirtualAllocEx(process, nullptr, bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!remotePath) {
        printf("[ERROR] VirtualAllocEx failed: %lu\n", GetLastError());
        CloseHandle(process);
        return 6;
    }

    SIZE_T written = 0;
    if (!WriteProcessMemory(process, remotePath, dllPath, bytes, &written) || written != bytes) {
        printf("[ERROR] WriteProcessMemory failed: %lu\n", GetLastError());
        VirtualFreeEx(process, remotePath, 0, MEM_RELEASE);
        CloseHandle(process);
        return 7;
    }

    uintptr_t remoteLoadLibrary = FindRemoteLoadLibraryA(pid);
    if (!remoteLoadLibrary) {
        printf("[ERROR] Could not resolve remote LoadLibraryA.\n");
        VirtualFreeEx(process, remotePath, 0, MEM_RELEASE);
        CloseHandle(process);
        return 8;
    }

    HANDLE thread = CreateRemoteThread(process, nullptr, 0,
        reinterpret_cast<LPTHREAD_START_ROUTINE>(remoteLoadLibrary), remotePath, 0, nullptr);
    if (!thread) {
        printf("[ERROR] CreateRemoteThread failed: %lu\n", GetLastError());
        VirtualFreeEx(process, remotePath, 0, MEM_RELEASE);
        CloseHandle(process);
        return 9;
    }

    DWORD waitResult = WaitForSingleObject(thread, 10000);
    if (waitResult != WAIT_OBJECT_0) {
        // Do not free remotePath while LoadLibraryA might still be reading it.
        // The small allocation will be reclaimed when the game process exits.
        printf("[ERROR] Remote LoadLibrary thread timed out or wait failed.\n");
        CloseHandle(thread);
        CloseHandle(process);
        return 10;
    }

    DWORD moduleResult = 0;
    GetExitCodeThread(thread, &moduleResult);
    CloseHandle(thread);
    VirtualFreeEx(process, remotePath, 0, MEM_RELEASE);
    CloseHandle(process);

    if (moduleResult == 0) {
        printf("[ERROR] LoadLibraryA returned NULL.\n");
        return 10;
    }

    printf("[OK] Probe DLL injected. Remote module handle: 0x%08lX\n", (unsigned long)moduleResult);
    printf("Check %%TEMP%%\\NBA06_D3D9PresentProbe.log after returning to the game.\n");
    return 0;
}
