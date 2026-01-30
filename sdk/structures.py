from ctypes import *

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
