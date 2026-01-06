import os
import ctypes
from ctypes import *
import time
import flet as ft
from flet import Colors as colors
from flet import Icons as icons
from datetime import datetime

# --- SDK CONFIGURATION ---
SDK_PATH = r"r:\C plus plus\General_NetSDK_Eng_Win64_IS_V3.060.0000001.0.R.250812\Bin"
if hasattr(os, 'add_dll_directory'):
    os.add_dll_directory(SDK_PATH)
else:
    os.environ['PATH'] = SDK_PATH + os.pathsep + os.environ['PATH']

try:
    netsdk = ctypes.WinDLL(os.path.join(SDK_PATH, "dhnetsdk.dll"))
except Exception as e:
    print(f"Error loading SDK: {e}")

# --- SDK CONSTANTS & STRUCTURES ---
LLONG = c_longlong
BYTE = c_ubyte

class NET_TIME(Structure):
    _fields_ = [
        ("dwYear", c_uint), ("dwMonth", c_uint), ("dwDay", c_uint),
        ("dwHour", c_uint), ("dwMinute", c_uint), ("dwSecond", c_uint)
    ]

class NET_IN_LOGIN_WITH_HIGH_LEVEL_SECURITY(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("szIP", c_char * 64),
        ("nPort", c_int),
        ("szUserName", c_char * 64),
        ("szPassword", c_char * 64),
        ("emSpecCap", c_int),
        ("pCapParam", c_void_p),
    ]

class NET_OUT_LOGIN_WITH_HIGH_LEVEL_SECURITY(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("stuDeviceInfo", BYTE * 1024),
        ("nError", c_int),
        ("byReserved", BYTE * 512)
    ]

class NET_FACERECOGNITION_FILTER_INFO(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("stStartTime", NET_TIME),
        ("stEndTime", NET_TIME),
        ("nChannelID", c_int),
        ("byReserved", BYTE * 512)
    ]

class NET_FACERECOGNITION_MATCH_OPTIONS(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("nSimilarity", c_int),
        ("byReserved", BYTE * 128)
    ]

class NET_IN_STARTFIND_FACERECONGNITION(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("nChannelID", c_int),
        ("stFilterInfo", NET_FACERECOGNITION_FILTER_INFO),
        ("stMatchOptions", NET_FACERECOGNITION_MATCH_OPTIONS),
        ("pBuffer", c_void_p),
        ("nBufferLen", c_uint),
        ("byReserved", BYTE * 256)
    ]

class NET_OUT_STARTFIND_FACERECONGNITION(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("lFindHandle", LLONG),
        ("nTotalCount", c_int),
        ("nToken", c_int),
        ("byReserved", BYTE * 256)
    ]

# --- GUI APPLICATION ---

def main(page: ft.Page):
    page.title = "Antigravity - Face Search Pro"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 0
    page.window.width = 1100
    page.window.height = 800
    page.window.resizable = False
    
    # State variables
    login_id = [0]
    selected_image_path = ft.Text("No image selected", italic=True, color=colors.GREY_400)
    
    # --- SDK Logic Wrappers ---
    def do_login(e):
        in_param = NET_IN_LOGIN_WITH_HIGH_LEVEL_SECURITY()
        in_param.dwSize = sizeof(in_param)
        in_param.szIP = ip_input.value.encode()
        in_param.nPort = int(port_input.value)
        in_param.szUserName = user_input.value.encode()
        in_param.szPassword = pass_input.value.encode()

        out_param = NET_OUT_LOGIN_WITH_HIGH_LEVEL_SECURITY()
        out_param.dwSize = sizeof(out_param)

        res = netsdk.CLIENT_LoginWithHighLevelSecurity(byref(in_param), byref(out_param))
        if res != 0:
            login_id[0] = res
            status_dot.color = colors.GREEN_ACCENT
            status_text.value = "Connected"
            login_btn.text = "Logout"
            login_btn.on_click = do_logout
            page.snack_bar = ft.SnackBar(ft.Text("Login Successful!"), bgcolor=colors.GREEN_800)
            page.snack_bar.open = True
        else:
            err = netsdk.CLIENT_GetLastError()
            page.snack_bar = ft.SnackBar(ft.Text(f"Login Failed. Error: {err}"), bgcolor=colors.RED_800)
            page.snack_bar.open = True
        page.update()

    def do_logout(e):
        if login_id[0]:
            netsdk.CLIENT_Logout(login_id[0])
            login_id[0] = 0
            status_dot.color = colors.RED_ACCENT
            status_text.value = "Disconnected"
            login_btn.text = "Login"
            login_btn.on_click = do_login
            page.update()

    # --- UI Components ---
    
    # Sidebar
    sidebar = ft.Container(
        content=ft.Column([
            ft.Text("FACE SEARCH", size=24, weight=ft.FontWeight.BOLD, color=colors.BLUE_ACCENT),
            ft.Divider(height=20, color=colors.TRANSPARENT),
            ft.ListTile(leading=ft.Icon(icons.DASHBOARD), title=ft.Text("Dashboard"), selected=True),
            ft.ListTile(leading=ft.Icon(icons.HISTORY), title=ft.Text("Search History")),
            ft.ListTile(leading=ft.Icon(icons.SETTINGS), title=ft.Text("Settings")),
            ft.Container(expand=True),
            ft.Container(
                content=ft.Row([
                    status_dot := ft.Icon(icons.CIRCLE, color=colors.RED_ACCENT, size=12),
                    status_text := ft.Text("Disconnected", size=12)
                ]),
                padding=10
            )
        ]),
        width=250,
        bgcolor=colors.BLACK26,
        padding=20,
    )

    # Login Card
    ip_input = ft.TextField(label="Device IP", value="192.168.1.108", border_color=colors.BLUE_700)
    port_input = ft.TextField(label="Port", value="37777", border_color=colors.BLUE_700)
    user_input = ft.TextField(label="Username", value="admin", border_color=colors.BLUE_700)
    pass_input = ft.TextField(label="Password", password=True, can_reveal_password=True, border_color=colors.BLUE_700)
    login_btn = ft.Button("Login", on_click=do_login, style=ft.ButtonStyle(bgcolor=colors.BLUE_800, color=colors.WHITE))

    login_section = ft.Container(
        content=ft.Column([
            ft.Text("Device Connection", size=20, weight=ft.FontWeight.BOLD),
            ft.Row([ip_input, port_input]),
            ft.Row([user_input, pass_input]),
            login_btn
        ], spacing=20),
        padding=30,
        bgcolor=colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=15,
    )

    # Search Section
    # FilePicker removed due to compatibility issues
    def on_image_path_change(e):
        selected_image_path.value = image_path_input.value
        selected_image_path.update()
        if os.path.exists(image_path_input.value):
            preview_img.src = image_path_input.value
            preview_img.visible = True
            preview_img.update()

    image_path_input = ft.TextField(label="Image Path", width=300, on_change=on_image_path_change)

    preview_img = ft.Image(src="", width=150, height=150, fit=ft.ImageFit.COVER, border_radius=10, visible=False)

    search_section = ft.Container(
        content=ft.Column([
            ft.Text("Search Parameters", size=20, weight=ft.FontWeight.BOLD),
            ft.Row([
                ft.Column([
                    image_path_input,
                    selected_image_path,
                    preview_img
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                ft.VerticalDivider(width=40),
                ft.Column([
                    ft.Text("Time Range", weight=ft.FontWeight.W_600),
                    ft.Row([
                        ft.TextField(label="Start Date", value="2024-01-01", width=150),
                        ft.TextField(label="End Date", value="2024-01-02", width=150),
                    ]),
                    ft.Slider(min=0, max=100, divisions=10, label="Similarity: {value}%", value=80),
                    ft.Button("START ANALYSIS", icon=icons.SEARCH, height=50, width=300, bgcolor=colors.GREEN_800)
                ])
            ])
        ]),
        padding=30,
        bgcolor=colors.SURFACE_CONTAINER_HIGHEST,
        border_radius=15,
    )

    # Main Layout
    main_content = ft.Container(
        content=ft.Column([
            login_section,
            ft.Divider(height=20, color=colors.TRANSPARENT),
            search_section,
            ft.Divider(height=20, color=colors.TRANSPARENT),
            ft.Text("Results", size=20, weight=ft.FontWeight.BOLD),
            ft.Container(
                content=ft.Text("No results yet. Start a search to see matches.", color=colors.GREY_500),
                alignment=ft.alignment.center,
                height=150
            )
        ], scroll=ft.ScrollMode.AUTO),
        expand=True,
        padding=30
    )

    page.add(
        ft.Row([
            sidebar,
            main_content
        ], expand=True, spacing=0)
    )

if __name__ == "__main__":
    ft.run(main)
