# smoke_test.py
from components.ui import vision_capture
from components.ai import detection_mocker

print("vision capture load config ok:", vision_capture._load_config(force=False) is not None)
print("sample detections:", detection_mocker.get_detections())
