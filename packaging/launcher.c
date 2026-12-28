// Load the bundled interpreter in the GUI process. Never spawn a background server.
#define UNICODE
#include <windows.h>
#include <wchar.h>

typedef int (*PythonMain)(int, wchar_t **);

int WINAPI WinMain(HINSTANCE instance, HINSTANCE prev, LPSTR cmd, int show) {
    wchar_t exe[32768], dll[32768];
    DWORD n = GetModuleFileNameW(NULL, exe, 32768);
    if (n && n < 32700) {
        wcscpy(dll, exe);
        wcscpy(wcsrchr(dll, L'\\') + 1, L"runtime\\python312.dll");
        HMODULE runtime = LoadLibraryExW(dll, NULL,
            LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
        if (runtime) {
            PythonMain run = (PythonMain)GetProcAddress(runtime, "Py_Main");
            wchar_t *args[] = {exe, L"-B", L"-m", L"desktop", NULL};
            if (run && run(4, args) == 0) return 0;
        }
    }
    MessageBoxW(NULL, L"Could not run CarryDeck. Please reinstall CarryDeck or extract the complete ZIP.",
                L"CarryDeck", MB_OK | MB_ICONERROR);
    return 1;
}
