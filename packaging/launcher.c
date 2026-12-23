/* Starts the bundled Python inside this process, so the app is one normal program with its own name and icon. */
#include <windows.h>
#include "name.h"      /* build.sh writes it: NAME, FOLDER, VERSION, NUMBERS */

typedef int (*PyMain)(int, wchar_t **);

int WINAPI wWinMain(HINSTANCE self, HINSTANCE prev, PWSTR cmd, int show) {
    /* A windowed program has no console. Drop whatever a terminal passed on, which Python may refuse to open. */
    SetStdHandle(STD_INPUT_HANDLE, NULL);
    SetStdHandle(STD_OUTPUT_HANDLE, NULL);
    SetStdHandle(STD_ERROR_HANDLE, NULL);
    wchar_t path[MAX_PATH * 4];
    GetModuleFileNameW(NULL, path, MAX_PATH * 4);
    HMODULE python = LoadLibraryW(L"python313.dll");
    PyMain run = python ? (PyMain)(void *)GetProcAddress(python, "Py_Main") : NULL;
    if (!run) {
        MessageBoxW(NULL, L"Some files are missing. Please install " NAME L" again.", NAME, MB_ICONERROR);
        return 1;
    }
    wchar_t *args[] = {path, L"-m", L"cocfarm", NULL};
    int code = run(3, args);
    if (code)
        MessageBoxW(NULL, NAME L" could not start or closed because of a problem.\nDetails are in %APPDATA%\\" FOLDER L"\\crash.txt",
                    NAME, MB_ICONERROR);
    return code;
}
