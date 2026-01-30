import ctypes
import os
from ctypes import *
from config import SDK_PATH
from sdk.structures import (
    NET_IN_LOGIN_WITH_HIGH_LEVEL_SECURITY,
    NET_OUT_LOGIN_WITH_HIGH_LEVEL_SECURITY,
    LLONG
)

class NetSDKClient:
    def __init__(self):
        self.sdk_dll = None
        self.is_initialized = False
        self._load_sdk()

    def _load_sdk(self):
        try:
            dll_path = os.path.join(SDK_PATH, "dhnetsdk.dll")
            if not os.path.exists(dll_path):
                print(f"[SDK] Error: dhnetsdk.dll not found at {dll_path}")
                return

            if hasattr(os, 'add_dll_directory'):
                try:
                    os.add_dll_directory(SDK_PATH)
                except Exception:
                    pass
            else:
                os.environ['PATH'] = SDK_PATH + os.pathsep + os.environ['PATH']

            self.sdk_dll = ctypes.WinDLL(dll_path)
            self.is_initialized = True
            print("[SDK] Library loaded successfully.")
        except Exception as e:
            print(f"[SDK] Failed to load DLL: {e}")
            self.is_initialized = False

    def init(self, disconnect_callback):
        """Initializes the SDK with a disconnect callback."""
        if not self.is_initialized or not self.sdk_dll:
            return False
            
        try:
            # CLIENT_Init(fDisConnect, dwUser)
            self.sdk_dll.CLIENT_Init(disconnect_callback, 0)
            return True
        except Exception as e:
            print(f"[SDK] Init error: {e}")
            return False

    def cleanup(self):
        if self.sdk_dll:
            self.sdk_dll.CLIENT_Cleanup()

    def login(self, ip, port, user, password):
        """Login to device. Returns (login_id, device_info)."""
        if not self.is_initialized:
            return 0, None

        stuInParam = NET_IN_LOGIN_WITH_HIGH_LEVEL_SECURITY()
        stuInParam.dwSize = sizeof(NET_IN_LOGIN_WITH_HIGH_LEVEL_SECURITY)
        stuInParam.szIP = ip.encode()
        stuInParam.nPort = int(port)
        stuInParam.szUserName = user.encode()
        stuInParam.szPassword = password.encode()
        stuInParam.emSpecCap = 0
        stuInParam.pCapParam = None

        stuOutParam = NET_OUT_LOGIN_WITH_HIGH_LEVEL_SECURITY()
        stuOutParam.dwSize = sizeof(NET_OUT_LOGIN_WITH_HIGH_LEVEL_SECURITY)

        lLoginID = self.sdk_dll.CLIENT_LoginWithHighLevelSecurity(
            byref(stuInParam),
            byref(stuOutParam)
        )

        if lLoginID == 0:
            err = self.sdk_dll.CLIENT_GetLastError()
            print(f"[SDK] Login Failed. Error Code: {err}")
            return 0, None
            
        return lLoginID, stuOutParam
    
    def logout(self, login_id):
        if self.sdk_dll and login_id > 0:
            self.sdk_dll.CLIENT_Logout(login_id)

    # Expose raw DLL for advanced usage if needed (temporarily)
    @property
    def dll(self):
        return self.sdk_dll
