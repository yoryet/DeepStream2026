import sys
import os
import cv2
import sqlite3
import numpy as np
import threading
import time
import shutil
import winsound
import uuid
import json
import logging
# import torch # Excluded in spec, but valid in python
# import deepface # Let's see
# import ultralytics 

print("Imports starting...")
try:
    import torch
    print("Torch imported")
except ImportError:
    print("Torch skipped")

try:
    from deepface import DeepFace
    print("DeepFace imported")
except ImportError:
    print("DeepFace skipped")

try:
    from ultralytics import YOLO
    print("YOLO imported")
except ImportError:
    print("YOLO skipped")

import face_recognition
from PIL import Image, ImageTk
from scipy.spatial.distance import cosine

print("All imports successful")
